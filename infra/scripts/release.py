"""Điều phối bản dùng thử. Không chạy trong container ứng dụng, không mount Docker socket."""

import argparse
import datetime as dt
import fcntl
import hashlib
import json
import os
import re
import secrets
import shutil
import subprocess as sp
import time
from contextlib import contextmanager
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RESTIC = "restic/restic:0.18.1@sha256:39d9072fb5651c80d75c7a811612eb60b4c06b32ffe87c2e9f3c7222e1797e76"
OPERATION_ERRORS = (
    OSError,
    sp.SubprocessError,
    ValueError,
    LookupError,
    TypeError,
    RuntimeError,
    SystemExit,
)
USERS = (
    "ceo.demo",
    "admin.demo",
    "qlcn.danang.demo",
    "thumua.hoang.demo",
    "sales.demo",
    "nhanvien.demo",
)
os.umask(0o077)


def check(condition, reason):
    if not condition:
        raise SystemExit(reason)


def now():
    return dt.datetime.now(dt.UTC).isoformat()


def run(*args, env=None, data=None, output=False, **opts):
    # Never include a secret in argv or replay child stderr on failure.
    if output:
        opts["stdout"] = sp.PIPE
    result = sp.run(args, input=data, env=env, check=True, **opts)
    return result.stdout.decode().strip() if output else ""


def write(path, value):
    temp = path.with_name(path.name + ".pending")
    temp.write_text(json.dumps(value, indent=2) + "\n")
    temp.replace(path)


def read(path):
    return json.loads(path.read_text())


def prepare(root, host, name):
    check(not root.exists(), "Thư mục đích phải mới.")
    check(re.fullmatch(r"tt8-[a-z0-9-]+", name), "Tên dự án phải bắt đầu bằng tt8-.")
    check(
        host == "localhost" or re.fullmatch(r"demo[.-][a-z0-9.-]+[.][a-z]{2,}", host),
        "Chỉ dùng tên miền phụ demo.",
    )
    root.mkdir(parents=True, mode=0o700)
    write(
        root / "target.json",
        {
            "name": name,
            "mode": "demo",
            "host": host,
            "machine": os.uname().nodename,
            "owner": "thientien",
            "enabled": host == "localhost",
            "db": secrets.token_hex(32),
            "admin": secrets.token_hex(32),
            "key": secrets.token_urlsafe(32),
            "restic": secrets.token_urlsafe(36),
            "id": secrets.token_hex(16),
        },
    )
    (root / "repository").mkdir()
    print("Đã tạo cấu hình riêng. Lưu khóa khôi phục vào kho bí mật trước khi dùng.")


class Demo:
    def __init__(self, root):
        self.root = root
        check(
            root.is_dir()
            and root.stat().st_uid == os.getuid()
            and not root.stat().st_mode & 0o077,
            "Cần thư mục đích riêng, quyền 700.",
        )
        path = root / "target.json"
        check(
            path.is_file()
            and path.stat().st_uid == os.getuid()
            and not path.stat().st_mode & 0o077,
            "Cần target.json riêng tư, quyền 600.",
        )
        cfg = self.cfg = read(path)
        check(
            cfg["mode"] == "demo"
            and cfg["owner"] == "thientien"
            and cfg["machine"] == os.uname().nodename
            and cfg["enabled"] is True
            and os.getenv("APP_MODE") == "demo"
            and re.fullmatch("[a-f0-9]{32}", cfg["id"]),
            "Sai đích hoặc demo chưa được cấp phép.",
        )
        self.name = cfg["name"]
        check(re.fullmatch(r"tt8-[a-z0-9-]+", self.name), "Sai định danh.")
        self.local = cfg["host"] == "localhost"
        if not self.local:
            check(
                re.fullmatch(r"demo[.-][a-z0-9.-]+[.][a-z]{2,}", cfg["host"])
                and cfg.get("approved_host") == cfg["host"]
                and cfg.get("ssh_recovery_checked") is True,
                "Chưa đối chiếu đích và đường quản trị dự phòng.",
            )
        check(
            all(re.fullmatch("[0-9a-f]{64}", cfg[k]) for k in ("admin", "db"))
            and len(cfg["key"]) >= 40
            and len(cfg["restic"]) >= 32,
            "Thiếu thông số bảo vệ demo.",
        )
        self.env = {
            "PATH": os.environ["PATH"],
            "HOME": os.environ["HOME"],
            "DEMO_PG_ADMIN": cfg["admin"],
            "DEMO_KEY": cfg["key"],
            "DEMO_HOST": cfg["host"],
            "DEMO_DB_URL": "postgresql+psycopg://tt:" + cfg["db"] + "@postgres/tt_demo",
            "TLS_DIRECTIVE": "tls internal" if self.local else "",
            "TLS_SUFFIX": ":18443" if self.local else "",
            "HTTP_BIND": "127.0.0.1:18080" if self.local else "0.0.0.0:80",
            "HTTPS_BIND": "127.0.0.1:18443" if self.local else "0.0.0.0:443",
        }
        if self.local and cfg.get("rehearsal_ports") is True:
            self.env.update(
                HTTP_BIND="127.0.0.1:28080",
                HTTPS_BIND="127.0.0.1:28443",
                TLS_SUFFIX=":28443",
            )
        self.url = "https://" + cfg["host"] + self.env["TLS_SUFFIX"]
        self.current = root / "current.json"
        if self.current.exists():
            self.select(read(self.current))

    def storage(self, name):
        for key in ("TT_RESTORED", "TT_POSTGRES", "TT_DOCUMENTS"):
            self.env.pop(key, None)
        if name is not None:
            check(re.fullmatch("tt8-recovery-[a-f0-9]{16}", name), "Sai đích phục hồi.")
            self.env.update(
                TT_RESTORED="true",
                TT_POSTGRES=name + "_postgres-data",
                TT_DOCUMENTS=name + "_documents",
            )

    def select(self, record):
        self.storage(record.get("storage"))
        self.release = record
        self.env.update(
            API_IMAGE=record["api"],
            UI_IMAGE=record["ui"],
            CADDY_IMAGE=record["proxy"],
            RELEASE=record["version"],
        )
        self.bundle = self.root / record["version"]
        for key in ("api", "ui", "proxy"):
            check(
                run(
                    "docker",
                    "image",
                    "inspect",
                    record[key],
                    "--format",
                    "{{.Id}}",
                    output=True,
                )
                == record[key + "_digest"],
                "Image đã thay đổi.",
            )
        for name in ("docker-compose.prod.yml", "Caddyfile"):
            check(
                hashlib.sha256((self.bundle / name).read_bytes()).hexdigest()
                == record[name],
                "Sai hash cấu hình bản dựng.",
            )

    def dc(self, *args, **options):
        return run(
            "docker",
            "compose",
            "--env-file",
            "/dev/null",
            "-p",
            self.name,
            "-f",
            str(self.bundle / "docker-compose.prod.yml"),
            *args,
            env=self.env,
            **options,
        )

    def sql(self, query):
        return self.dc(
            "exec",
            "-T",
            "postgres",
            "psql",
            "-XqAt",
            "-v",
            "ON_ERROR_STOP=1",
            "-U",
            "postgres",
            "-d",
            "tt_demo",
            data=query.encode(),
            output=True,
        )

    def target(self):
        check(
            self.sql("select current_database(),current_setting('tt.demo_id',true)")
            == "tt_demo|" + self.cfg["id"],
            "Không khớp định danh database demo.",
        )

    def image(self, tag, dev):
        sha = run("git", "-C", ROOT, "rev-parse", "HEAD", output=True)
        check(
            re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+-[a-z0-9.]+", tag),
            "Dùng SemVer ứng viên.",
        )
        if dev:
            check(self.local, "Bản đang phát triển chỉ dùng loopback.")
        else:
            check(
                not run("git", "-C", ROOT, "status", "--porcelain", output=True),
                "Cần cây git sạch.",
            )
            check(
                self.local or self.cfg.get("approved_sha") == sha,
                "Chưa cấp quyền cho SHA này.",
            )
        version = tag + "-" + sha[:12] + ("-work" if dev else "")
        bundle = self.root / version
        bundle.mkdir()
        info = {"version": version, "sha": sha, "built": now()}
        for file in ("docker-compose.prod.yml", "Caddyfile"):
            shutil.copyfile(ROOT / "infra" / file, bundle / file)
            (bundle / file).chmod(0o644)
            info[file] = hashlib.sha256((bundle / file).read_bytes()).hexdigest()
        for key, folder in (
            ("api", "backend"),
            ("ui", "frontend"),
            ("proxy", "infra/caddy"),
        ):
            image = f"{self.name}-{key}:{version}"
            run(
                "docker",
                "build",
                "--build-arg",
                "REVISION=" + sha,
                "-t",
                image,
                ROOT / folder,
            )
            info[key] = image
            info[key + "_digest"] = run(
                "docker", "image", "inspect", image, "--format", "{{.Id}}", output=True
            )
        self.select(info)
        self.dc("config", "-q")
        write(bundle / "images.json", info)
        print(version)

    def cli(self, *args, **opts):
        return self.dc("run", "--no-deps", "--rm", "-T", "backend", *args, **opts)

    def empty(self):
        check(not self.current.exists(), "Cài mới phải dùng đích trắng.")
        check(
            not run(
                "docker",
                "volume",
                "ls",
                "-q",
                "--filter",
                "label=com.docker.compose.project=" + self.name,
                output=True,
            ),
            "Dự án đã có volume.",
        )
        volumes = run("docker", "volume", "ls", "-q", output=True).splitlines()
        check(
            not any(vol.startswith(self.name + "_") for vol in volumes),
            "Tên volume đã được dùng. Hãy chọn tên dự án mới.",
        )
        self.dc("up", "-d", "--wait", "postgres")
        self.sql(
            "CREATE ROLE tt LOGIN PASSWORD '"
            + self.cfg["db"]
            + "'; ALTER DATABASE tt_demo OWNER TO tt; ALTER DATABASE tt_demo SET tt.demo_id='"
            + self.cfg["id"]
            + "';"
        )
        self.target()
        # Docker initializes both Caddy volumes once, without giving Caddy any capabilities.
        self.dc(
            "run",
            "--rm",
            "--no-deps",
            "-T",
            "--user",
            "0:0",
            "--cap-add",
            "CHOWN",
            "--entrypoint",
            "chown",
            "caddy",
            "-R",
            "10001:10001",
            "/data",
            "/config",
        )

    def accounts(self, users):
        self.target()
        creds = {name: secrets.token_urlsafe(27) for name in users}
        name = "accounts-" + secrets.token_hex(5) + ".json"
        write(self.root / name, creds)
        self.cli("python", "-m", "app.demo.access", data=json.dumps(creds).encode())
        write(self.root / "issued.json", {"name": name, "at": now()})

    def verify_running(self):
        ids = self.dc(
            "ps", "-q", "worker", "frontend", "backend", "caddy", output=True
        ).splitlines()
        check(len(ids) == 4, "Cần đúng một container cho mỗi dịch vụ ứng dụng.")
        template = '{{index .Config.Labels "com.docker.compose.service"}} {{.Image}} {{.Config.User}}'
        lines = run(
            "docker", "inspect", "--format", template, *ids, output=True
        ).splitlines()
        expected = {
            f"{service} {self.release[key + '_digest']} 10001:10001"
            for service, key in (
                ("worker", "api"),
                ("backend", "api"),
                ("frontend", "ui"),
                ("caddy", "proxy"),
            )
        }
        check(set(lines) == expected, "Sai image hoặc tài khoản chạy dịch vụ.")

    def health(self):
        self.verify_running()
        ca = []
        if self.local:
            cert = self.root / "local.crt"
            pending = cert.with_suffix(".new")
            with pending.open("wb") as f:
                self.dc(
                    "exec",
                    "-T",
                    "caddy",
                    "cat",
                    "/data/caddy/pki/authorities/local/root.crt",
                    stdout=f,
                )
            pending.replace(cert)
            ca = ["--cacert", str(cert)]

        def get(path):
            return run(
                "curl",
                "--noproxy",
                "*",
                "--max-time",
                "10",
                "-fsS",
                *ca,
                self.url + path,
                output=True,
            )

        check(json.loads(get("/health")) == {"ready": True}, "Chưa sẵn sàng")
        login = get("/dang-nhap")
        check(
            "DỮ LIỆU GIẢ LẬP" in login
            and self.release["version"] in login
            and "Đăng nhập" in login,
            "Sai phiên bản giao diện",
        )
        check(bool(json.loads(get("/api/auth/csrf"))["token"]), "Sai định tuyến")
        print(self.release["version"], "HTTPS OK")

    def up(self):
        self.dc("up", "-d", "--wait", "--wait-timeout", "160")
        for i in range(20):
            try:
                self.health()
                return
            except sp.CalledProcessError:
                if i == 19:
                    raise
                time.sleep(3)

    def finish_local(self, version):
        """Resume a seeded loopback install interrupted during HTTPS startup."""
        check(
            self.local and not self.current.exists(),
            "Chỉ áp dụng cho cài thử chưa xong.",
        )
        check(
            re.fullmatch("[a-z0-9.-]+", version) and ".." not in version,
            "Sai phiên bản.",
        )
        info = read(self.root / version / "images.json")
        check(info["version"] == version, "Sai phiên bản.")
        self.select(info)
        self.target()
        info["schema"] = self.sql("select version_num from alembic_version")
        check(
            info["schema"] == "0008"
            and self.sql("select count(*) from report_run where status='PUBLISHED'")
            == "71"
            and self.sql("select count(*) from kiot where source_type='demo'") == "5"
            and self.sql("select count(*) from document_version") == "21"
            and set(read(self.root / read(self.root / "issued.json")["name"]))
            == set(USERS),
            "Chưa có bộ mẫu và tài khoản đầy đủ.",
        )
        self.cli("alembic", "check")
        self.up()
        write(self.current, info)

    def rollback(self, old):
        self.select(old)
        self.target()
        check(
            self.sql("select version_num from alembic_version") == old["schema"],
            "Schema không tương thích. Phục hồi sang đích mới.",
        )
        self.up()
        write(self.current, old)

    def preflight(self):
        check(
            shutil.disk_usage(self.root).free >= 3 * 1024**3, "Cần ít nhất 3 GiB trống."
        )
        check(shutil.which("curl") and shutil.which("docker"), "Cần curl và Docker.")
        run("docker", "compose", "version")
        run("docker", "version", "--format", "{{.Server.Version}}")
        if self.current.exists():
            self.target()
            self.dc("config", "-q")
        print("Kiểm tra đích", self.name, self.url)

    def deploy(self, version, first, inject=False, resume=False, migrate_m7=False, transfer=None):
        check(
            re.fullmatch("[a-z0-9.-]+", version) and ".." not in version,
            "Sai phiên bản.",
        )
        info = read(self.root / version / "images.json")
        check(
            info["version"] == version
            and (
                self.local
                or (
                    not version.endswith("-work")
                    and self.cfg.get("approved_sha") == info["sha"]
                )
            ),
            "Sai phiên bản được phép.",
        )
        check(
            shutil.disk_usage(self.root).free >= 3 * 1024**3, "Cần ít nhất 3 GiB trống."
        )
        if first:
            self.select(info)
            if migrate_m7:
                from import_m7 import import_copy

                import_copy(self, info)
                return
            if resume:
                check(not self.current.exists(), "Đã cài đặt.")
                self.target()
                check(
                    self.sql("select count(*) from pg_tables where schemaname='public'")
                    == "0",
                    "Chỉ tiếp tục cài từ đích đã xác minh và chưa có bảng.",
                )
            else:
                self.empty()
        else:
            from archive import backup, targets
            from upgrade import upgrade_copy

            if transfer is not None:
                from attended import Attended

                check(isinstance(transfer, Attended) and self.release["schema"] == "0008",
                      "Chỉ nâng bản demo M8.")
            else:
                check(self.local or "offsite" in targets(self), "Thiếu kho ngoài máy.")
            self.target()
            old = read(self.current)
            check(self.release == old, "Đã thay đổi bản đang chạy.")
            check(old["version"] != version, "Bản này đã chạy.")
            if old["schema"] == "0008":
                upgrade_copy(self, old, info, inject, transfer=transfer)
                return
            if old.get("storage"):
                info["storage"] = old["storage"]
            backup(self)
            if version != old["version"]:
                write(self.root / "previous.json", old)
            self.select(info)
        try:
            self.cli("alembic", "upgrade", "head")
            info["schema"] = self.sql("select version_num from alembic_version")
            if first:
                check(
                    self.sql("select count(*) from app_user") == "0",
                    "Không seed trên DB có người dùng.",
                )
                self.env["DEMO_PASSWORD"] = secrets.token_urlsafe(32)
                self.dc(
                    "run",
                    "--rm",
                    "--no-deps",
                    "-T",
                    "-e",
                    "DEMO_PASSWORD",
                    "backend",
                    "python",
                    "-m",
                    "app.demo.generator",
                )
                self.env.pop("DEMO_PASSWORD")
                self.cli("python", "-m", "app.demo.library")
                self.accounts(USERS if self.local else USERS[:2])
            if inject:
                check(self.local, "Không thử lỗi trên máy chủ.")
                self.dc("stop", "frontend")
                raise RuntimeError("Diễn tập lỗi sau migration")
            self.up()
            write(self.current, info)
        except (Exception, SystemExit):
            if first:
                self.dc("stop", "caddy")
            else:
                self.rollback(old)
            raise


@contextmanager
def locked(root):
    with (root / "lock").open("a") as stream:
        fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield


def main():
    p = argparse.ArgumentParser()
    p.add_argument(
        "action",
        choices=[
            "init",
            "import-m7",
            "finish-local",
            "preflight",
            "resume",
            "build",
            "install",
            "upgrade",
            "rollback",
            "health",
            "restart",
            "rehearse-rollback",
            "backup",
            "restore",
            "monitor",
            "close",
            "rotate",
            "schedule",
        ],
    )
    p.add_argument("arg", nargs="?")
    p.add_argument("--host", default="localhost")
    p.add_argument("--work", action="store_true")
    p.add_argument("--operator-run", help="Phiên sao lưu demo có người trực")
    args = p.parse_args()
    if args.operator_run is not None:
        check(args.action in {"backup", "upgrade"} and not args.work,
              "Chỉ dùng phiên trực với backup hoặc upgrade.")
    check(os.getenv("TT_DEMO_DIR"), "Chưa chỉ định TT_DEMO_DIR.")
    check(os.getenv("APP_MODE") == "demo", "Cần đặt APP_MODE=demo.")
    root = Path(os.environ["TT_DEMO_DIR"]).resolve()
    if args.action == "init":
        prepare(root, args.host, args.arg)
        return
    with locked(root):
        app = Demo(root)
        transfer = None
        if args.operator_run is not None:
            from attended import Attended

            app.preflight()
            app.health()
            transfer = Attended(app, args.operator_run)
            if args.action == "backup":
                phase = "trial" if app.release["schema"] == "0008" else "after"
                transfer.trial(app, phase)
                return
        match args.action:
            case "preflight":
                app.preflight()
            case "finish-local":
                app.finish_local(args.arg)
            case "import-m7":
                app.deploy(args.arg, True, migrate_m7=True)
            case "build":
                app.image(args.arg, args.work)
            case "install" | "upgrade" | "resume":
                app.deploy(
                    args.arg, args.action != "upgrade", resume=args.action == "resume", transfer=transfer
                )
            case "rehearse-rollback":
                check(
                    app.local and app.cfg.get("rehearsal_ports") is True,
                    "Chỉ thử lỗi trên bản sao loopback cổng diễn tập.",
                )
                original = read(app.current)
                check(original["version"] != args.arg, "Cần hai bản dựng khác nhau.")
                try:
                    app.deploy(args.arg, False, inject=True)
                except RuntimeError as error:
                    if str(error) != "Diễn tập lỗi sau migration":
                        raise
                    check(read(app.current) == original, "Chưa quay lại bản cũ.")
                    app.health()
                    print("Đã quay lại bản cũ sau lỗi có kiểm soát.")
                else:
                    raise SystemExit("Không tái hiện được lỗi triển khai.")
            case "rollback":
                app.rollback(read(root / "previous.json"))
            case "restart":
                app.target()
                app.dc("restart")
                app.up()
            case "health":
                app.health()
            case "backup" | "restore" | "monitor" | "schedule":
                from archive import manage

                manage(app, args.action, args.arg)
            case "rotate":
                app.accounts(USERS if app.local else USERS[:2])
            case "close":
                from archive import backup

                backup(app)
                app.accounts([])
                app.dc("stop", "caddy")


if __name__ == "__main__":
    main()
