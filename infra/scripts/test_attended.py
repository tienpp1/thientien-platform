"""Offline regression tests for attended backups. All targets are disposable."""

import json
import os
import secrets
import shutil
import subprocess
import sys
import unittest
import zipfile
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

import attended
import receive_demo
import windows_drive
from archive import digest
from release import Demo, main, prepare, read, write
from upgrade import upgrade_copy


class AttendedTest(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.dir = Path(temp.name)
        self.root = self.dir / "target"
        prepare(self.root, "localhost", "tt8-test")
        self.cfg = read(self.root / "target.json")
        self.run_id = secrets.token_hex(16)
        self.sha = secrets.token_hex(20)
        self.payload = self.dir / "encrypted"
        self.payload.write_bytes(os.urandom(300))
        self.offer = {
            "run": self.run_id,
            "phase": "trial",
            "schema": "0008",
            "source": self.sha,
            "version": "0.8.0-rc.4-" + self.sha[:12],
            "sha": self.sha,
            "host": self.cfg["host"],
            "target": self.cfg["id"],
            "machine": self.cfg["machine"],
            "size": self.payload.stat().st_size,
            "digest": digest(self.payload),
            "snapshot": secrets.token_hex(32),
            "repo": secrets.token_hex(32),
            "nonce": secrets.token_hex(32),
            "manifest": secrets.token_hex(32),
        }
        env = patch.dict("os.environ", APP_MODE="demo", TT_DEMO_DIR=str(self.root))
        env.start()
        self.addCleanup(env.stop)

    def test_batched_restore_checks_match_the_individual_queries(self):
        from archive import summary

        def verify(schema):
            calls = []

            def sql(q):
                calls.append(q)
                if "alembic_version" in q:
                    return schema
                if "BEGIN" in q:
                    return "\n".join(answers[line] for line in q.splitlines()[1:-1])
                answers[q] = "0|" if len(answers) % 2 == 0 else f"{len(answers)}|1"
                return answers[q]

            answers = {}
            expected = summary(sql)
            calls.clear()
            self.assertEqual(summary(sql, batch=True), expected)
            self.assertEqual(len(calls), 2)
            with self.assertRaises(SystemExit):
                summary(lambda q: schema if "alembic" in q else "0|", batch=True)

        for schema in ("0008", "0009"):
            with self.subTest(schema=schema):
                verify(schema)

    def test_closed_by_default(self):
        app = Demo(self.root)
        with self.assertRaises(SystemExit):
            attended.Attended(app, self.run_id)
        app.cfg["rehearsal_ports"] = True
        for bad in ("", "../etc", "local", "0" * 31):
            with self.assertRaises(SystemExit):
                attended.Attended(app, bad)
        with patch("attended.run", return_value=self.sha):
            attended.Attended(app, self.run_id)
            with self.assertRaises(FileExistsError):
                attended.Attended(app, self.run_id)
        (self.root / "offsite.json").touch()
        with self.assertRaises(SystemExit):
            attended.Attended(app, secrets.token_hex(16))
        for args in (
            ["install"],
            ["backup", "--work"],
            ["rollback"],
            ["build"],
            ["resume"],
        ):
            with (
                patch.object(
                    sys, "argv", ["release", *args, "--operator-run", self.run_id]
                ),
                self.assertRaises(SystemExit),
            ):
                main()

    def test_binding(self):
        def validate(offer):
            receive_demo.validate(offer, self.cfg, self.run_id, "trial", self.sha)

        validate(self.offer)
        for name, value in {
            "run": "e" * 32,
            "phase": "final",
            "host": "demo.example.org",
            "sha": "a" * 40,
            "schema": "0009",
            "target": "b" * 32,
            "machine": "other",
            "source": "f" * 40,
            "size": attended.LIMIT + 1,
            "version": "wrong",
            "snapshot": "../folder",
        }.items():
            with self.subTest(name=name), self.assertRaises(SystemExit):
                validate(dict(self.offer, **{name: value}))

    def test_receipt_nonce_deadline_recovery_and_cancellation(self):
        offer = self.offer
        reply = {"nonce": offer["nonce"], "proof": attended.proof(self.cfg, offer)}
        p = self.dir / "received.json"
        write(p, reply)

        def wait(data=offer, seconds=1, cfg=None):
            attended.wait_for_return(self.dir, cfg or self.cfg, data, seconds)

        wait()
        for field in offer:
            with self.subTest(field=field), self.assertRaises(SystemExit):
                wait(dict(offer, **{field: "changed"}))
        for field in ("restic", "admin", "key", "db", "id"):
            with self.assertRaises(SystemExit):
                wait(cfg=dict(self.cfg, **{field: "wrong"}))
        with self.assertRaises(SystemExit):
            wait(seconds=0)
        (self.dir / "cancel").touch()
        with self.assertRaises(SystemExit):
            wait()

    def test_transport_reopens_the_final_file_and_refuses_overwrite(self):
        sent = []

        def upload(source, reply):
            self.assertFalse(source.name.endswith(".part"))
            self.assertEqual(source.read(), self.payload.read_bytes())
            self.assertEqual(reply["proof"], attended.proof(self.cfg, self.offer))
            sent.append(source.name)

        def receive():
            receive_demo.receive(
                self.dir,
                self.offer,
                self.cfg,
                lambda out: out.write(self.payload.read_bytes()),
                upload,
                Mock(),
            )

        receive()
        self.assertEqual(len(sent), 1)
        with self.assertRaises(SystemExit):
            receive()
        self.assertEqual(len(sent), 1)

    def test_ssh_return_truncated_and_duplicate(self):
        args = [sys.executable, "-I", "-B", "-c", receive_demo.UPLOAD, str(self.dir)]

        def upload(body):
            return subprocess.run(
                args, input=body, capture_output=True, check=False
            ).returncode

        write(self.dir / "offer.json", dict(self.offer, size=3))
        self.assertNotEqual(upload(b"incomplete"), 0)
        self.assertFalse((self.dir / "received.json").exists())
        self.assertEqual(upload(b'{"ok":1}\nabc'), 0)
        self.assertEqual((self.dir / "return.zip").read_bytes(), b"abc")
        self.assertNotEqual(upload(b'{"ok":1}\ndef'), 0)
        with self.assertRaises(SystemExit):
            attended.unpack(self.dir / "return.zip", self.dir / "new", self.offer)

    def test_download_cut_corrupt_full_or_disconnected(self):
        body = self.payload.read_bytes()
        for i, (copy, space) in enumerate(
            [
                (Mock(side_effect=ConnectionError), Mock()),
                (lambda f: f.write(body[:-1]), Mock()),
                (lambda f: f.write(b"x" * len(body)), Mock()),
                (Mock(), Mock(side_effect=OSError(28, "full"))),
                (lambda f: f.write(body), Mock(side_effect=[None, SystemExit])),
            ]
        ):
            dest = self.dir / str(i)
            dest.mkdir()
            upload = Mock()
            with self.assertRaises((SystemExit, OSError)):
                receive_demo.receive(dest, self.offer, self.cfg, copy, upload, space)
            upload.assert_not_called()
            self.assertFalse(any(p for p in dest.iterdir() if p.suffix != ".part"))

    def test_new_repository_no_source_fallback(self):
        repo = self.dir / "source"
        for name in (
            "config",
            "snapshots/" + self.offer["snapshot"],
            "data/ab/" + "a" * 64,
            "index/" + "2" * 64,
            "keys/" + "3" * 64,
        ):
            path = repo / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(os.urandom(20))
        bundle = self.dir / "vault.zip"
        attended.pack(repo, bundle)

        def extract(out):
            attended.unpack(
                bundle,
                self.dir / out,
                dict(self.offer, size=bundle.stat().st_size, digest=digest(bundle)),
            )

        shutil.rmtree(repo)
        extract("separate")
        self.assertEqual(
            sum(p.is_file() for p in (self.dir / "separate").rglob("*")), 5
        )
        with zipfile.ZipFile(bundle, "a") as z:
            z.writestr("../unsafe", b"")
        with self.assertRaises(SystemExit):
            extract("invalid")
        with zipfile.ZipFile(bundle, "w") as z:
            z.writestr("config", b"")
        with self.assertRaises(SystemExit):
            extract("missing")

    def test_no_fallback_when_volume_changes(self):
        mounted = json.dumps(
            {"filesystems": [{"target": "/mnt/e", "source": "E:\\", "fstype": "9p"}]}
        )
        with (
            patch("windows_drive.sp.check_output", return_value=mounted),
            patch(
                "windows_drive.sp.run",
                return_value=Mock(returncode=0, stdout=b"second"),
            ),
            self.assertRaises(SystemExit),
        ):
            windows_drive.check_drive(1, b"first")
        with (
            patch(
                "windows_drive.sp.check_output",
                return_value=mounted.replace("E:", "D:"),
            ),
            self.assertRaises(SystemExit),
        ):
            windows_drive.check_drive(1)

    def test_roundtrip_reads_new_file_and_proves_presence_after_restore(self):
        # The adapter emulates SSH exec only. Real copy, acknowledgment,
        # challenge and separate processes. No port or network connection.
        base = self.dir / "phase"
        base.mkdir()
        write(base / "offer.json", self.offer)
        write(base / "restored.json", self.offer)
        challenge = dict(self.offer, nonce=secrets.token_hex(32), purpose="cutover")
        write(base / "challenge.json", challenge)
        shutil.copyfile(self.payload, base / "vault.zip")
        exec_remote = [
            sys.executable,
            "-I",
            "-B",
            "-c",
            "import os,shlex,sys; args=shlex.split(sys.argv[1]);os.execvp(args[0],args)",
        ]
        receive_demo.transfer(
            exec_remote,
            str(base),
            self.dir,
            self.cfg,
            self.run_id,
            "trial",
            self.sha,
            Mock(),
            source=self.sha,
            cutover=True,
        )
        self.assertEqual(digest(base / "return.zip"), self.offer["digest"])
        self.assertEqual(
            read(self.dir / ("trial-" + self.offer["nonce"]) / "restored.json"),
            self.offer,
        )
        attended.wait_for_return(base, self.cfg, self.offer, seconds=1)
        attended.wait_for_return(
            base, self.cfg, challenge, seconds=1, ticket_name="ready.json"
        )
        with self.assertRaises(SystemExit):
            attended.wait_for_return(
                base, self.cfg, self.offer, seconds=1, ticket_name="ready.json"
            )

    def test_ssh_only_pinned_hosts_and_no_forwarding(self):
        args = receive_demo.ssh_args("operator@192.0.2.15", 2200, "test_key")
        for option in (
            "BatchMode=yes",
            "ForwardAgent=no",
            "StrictHostKeyChecking=yes",
            "UpdateHostKeys=no",
            "IdentitiesOnly=yes",
            "ClearAllForwardings=yes",
        ):
            self.assertIn("-o" + option, args)


class CutoverTest(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.app = Mock(
            local=True, root=Path(temp.name), env={}, url="https://localhost:28443"
        )
        self.app.current = self.app.root / "current.json"
        self.old = {"schema": "0008", "version": "M8"}
        write(self.app.current, self.old)
        self.new = {"sha": "b" * 40, "version": "CEO"}
        self.app.sql.side_effect = lambda s: (
            "0008" if "alembic" in s else "6" if "app_user" in s else "0"
        )
        self.transfer = Mock()
        self.other = Mock()
        self.other.name = "tt8-recovery-" + "a" * 16
        self.transfer.roundtrip.return_value = self.other, {"schema": "0008"}

    def start(self):
        upgrade_copy(self.app, self.old, self.new, False, transfer=self.transfer)

    def test_trial_interruption_and_real_alarm(self):
        import signal

        previous = signal.getsignal(signal.SIGALRM)
        self.transfer.trial.side_effect = ConnectionError
        with self.assertRaises(ConnectionError):
            self.start()
        self.app.dc.assert_not_called()
        self.transfer.trial.side_effect = None
        self.transfer.roundtrip.side_effect = lambda *_: signal.raise_signal(
            signal.SIGALRM
        )
        with self.assertRaisesRegex(SystemExit, "hết thời gian"):
            self.start()
        self.app.rollback.assert_called_once_with(self.old)
        self.assertEqual(0, signal.alarm(0))
        self.assertEqual(previous, signal.getsignal(signal.SIGALRM))

    def test_loss_before_pause_never_interrupts(self):
        self.transfer.confirm.side_effect = SystemExit("timeout")
        with self.assertRaises(SystemExit):
            self.start()
        self.app.dc.assert_not_called()
        self.app.rollback.assert_not_called()

    def test_active_login_race_aborts(self):
        self.app.sql.side_effect = ["0008", "6", "0", "1"]
        with self.assertRaises(SystemExit):
            self.start()
        self.transfer.roundtrip.assert_not_called()
        self.app.rollback.assert_called_once_with(self.old)

    def test_disconnect_after_pause(self):
        self.transfer.roundtrip.side_effect = SystemExit("deadline")
        with self.assertRaises(SystemExit):
            self.start()
        self.app.rollback.assert_called_once_with(self.old)
        self.assertEqual(read(self.app.current), self.old)

    def test_migration_failure(self):
        self.other.cli.side_effect = RuntimeError
        with self.assertRaises(RuntimeError):
            self.start()
        self.other.dc.assert_called_once_with("down")
        self.app.rollback.assert_called_once_with(self.old)
        self.assertEqual(read(self.app.current), self.old)

    @patch("upgrade.verify_migration")
    @patch("upgrade.summary")
    @patch("upgrade.attach")
    @patch("upgrade.run", return_value="200")
    def test_https_not_held_switches_back(self, run, attach, *_):
        with self.assertRaises(SystemExit):
            self.start()
        self.assertEqual(attach.call_count, 2)
        attach.assert_called_with(self.app, self.old)
        self.app.rollback.assert_called_once_with(self.old)
        self.assertEqual(read(self.app.current), self.old)
        self.assertNotIn("TT_REVIEW", self.app.env)

    @patch("upgrade.verify_migration")
    @patch("upgrade.summary")
    @patch("upgrade.attach")
    @patch("upgrade.run", return_value="503")
    def test_never_restore_over_accepted_writes(self, *_):
        self.app.up.side_effect = [None, RuntimeError("interrupted after acceptance")]
        with self.assertRaises(RuntimeError):
            self.start()
        self.app.rollback.assert_not_called()
        self.assertEqual(read(self.app.current)["storage"], self.other.name)
