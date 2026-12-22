"""Host operational checks, no real HTTP requests or database."""

import datetime as dt
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

import monitor
from archive import digest
from release import Demo, prepare, read, write


class OperationsTest(unittest.TestCase):
    def setUp(self):
        env = patch.dict("os.environ", APP_MODE="demo")
        env.start()
        self.addCleanup(env.stop)
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name) / "testing"
        prepare(self.root, "localhost", "tt8-test")

    def test_target(self):
        cfg = read(self.root / "target.json")
        cfg["host"] = "demo.example.org"
        write(self.root / "target.json", cfg)
        with self.assertRaises(SystemExit):
            Demo(self.root)
        cfg["host"] = "localhost"
        cfg["mode"] = "production"
        write(self.root / "target.json", cfg)
        with self.assertRaises(SystemExit):
            Demo(self.root)

    def test_image_pin(self):
        demo = Demo(self.root)
        bundle = self.root / "trial"
        bundle.mkdir()
        info = {
            "version": "trial",
            "api": "a",
            "ui": "b",
            "api_digest": "d",
            "ui_digest": "d",
            "proxy": "c",
            "proxy_digest": "d",
        }
        for file in ("Caddyfile", "docker-compose.prod.yml"):
            (bundle / file).write_text("test")
            info[file] = digest(bundle / file)
        with patch("release.run", return_value="d"):
            demo.select(info)
            (bundle / "Caddyfile").write_text("bad")
            with self.assertRaises(SystemExit):
                demo.select(info)

    def test_alert_and_recovery(self):
        app = Mock(root=self.root, local=False)
        (self.root / "offsite.json").touch()
        (self.root / "telegram.json").touch()
        send = Mock()
        app.sql.side_effect = lambda sql: "BLOCKED" if "report_run" in sql else "f"
        with patch("monitor.shutil.disk_usage", return_value=Mock(used=81, total=100)):
            for _ in range(2):
                with self.assertRaises(SystemExit):
                    monitor.monitor(app, False, send)
        send.assert_called_once()
        for code in ("WORKER", "BACKUP_LOCAL", "BLOCK", "DISK"):
            self.assertIn(code, send.call_args.args[1])
        app.sql.side_effect = lambda sql: "f" if "audit_log" in sql else "t"
        with patch("monitor.shutil.disk_usage", return_value=Mock(used=80, total=100)):
            monitor.monitor(app, False, send)
        self.assertEqual(send.call_count, 2)
        self.assertIn("Đã phục hồi", send.call_args.args[1])

    def test_schedule(self):
        app = Mock(root=self.root)
        stamp = dt.datetime(2026, 12, 20, 1, 29, tzinfo=monitor.ZONE)
        with patch("monitor.backup") as backup, patch("monitor.restore") as restore:
            monitor.jobs(app, stamp)
            backup.assert_not_called()
            for minute in [1, 2, 95, 96]:
                monitor.jobs(app, stamp + dt.timedelta(minutes=minute))
            backup.assert_called_once()
            restore.assert_called_once_with(app, "local")

    def test_backup_destinations_are_independent(self):
        from archive import backup

        app = Mock(root=self.root, local=True, cfg={"id": "demo"})
        (self.root / "rehearsal").mkdir()

        def run_restic(app, target, stage, action, *args):
            if target == "local":
                raise OSError()
            if action == "cat":
                return '{"id":"second"}'
            if action == "backup":
                return '{"snapshot_id":"separate"}'
            if action == "forget":
                self.assertIn("--dry-run", args)

        with (
            patch("archive.save"),
            patch("archive.restic", side_effect=run_restic),
            self.assertRaisesRegex(SystemExit, "Lỗi kho local"),
        ):
            backup(app)
        self.assertEqual(read(self.root / "latest-rehearsal")["snapshot"], "separate")
        self.assertFalse((self.root / "latest-local").exists())

    def test_lock_and_missing_mode(self):
        from release import locked

        with patch.dict("os.environ", APP_MODE=""), self.assertRaises(SystemExit):
            Demo(self.root)
        with locked(self.root), self.assertRaises(BlockingIOError), locked(self.root):
            self.fail("Không được lấy khóa hai lần.")

    def test_weekly_restore_checks_both_targets_after_failure(self):
        app = Mock(root=self.root, local=True)
        (self.root / "rehearsal").mkdir()
        stamp = dt.datetime(2026, 12, 20, 3, 0, tzinfo=monitor.ZONE)
        with (
            patch("monitor.backup"),
            patch("monitor.restore", side_effect=[OSError(), None]) as restore,
        ):
            self.assertIn("RESTORE_JOB", monitor.jobs(app, stamp))
            self.assertEqual(
                [call.args[1] for call in restore.call_args_list],
                ["local", "rehearsal"],
            )

    def test_live_image_and_worker_count(self):
        app = Demo(self.root)
        app.release = {"api_digest": "api", "ui_digest": "ui", "proxy_digest": "edge"}
        rows = "worker api 10001:10001\nbackend api 10001:10001\nfrontend ui 10001:10001\ncaddy edge 10001:10001"
        with (
            patch.object(app, "dc", return_value="a\nb\nc\nd") as dc,
            patch("release.run", return_value=rows) as inspect,
        ):
            app.verify_running()
            inspect.return_value = rows.replace("worker api", "worker stale")
            with self.assertRaises(SystemExit):
                app.verify_running()
            inspect.return_value = rows
            dc.return_value += "\ne"
            with self.assertRaises(SystemExit):
                app.verify_running()

    def test_backup_compares_all_ceo_history_only_after_upgrade(self):
        from archive import summary

        def snapshot(version):
            def sql(q):
                return version if "alembic_version" in q else "1|verified"

            return summary(sql)

        names = {"plan_edition", "plan_confirmation", "report_confirmation"}
        self.assertFalse(names.intersection(snapshot("0008")))
        self.assertTrue(names <= snapshot("0009").keys())

    def test_server_upgrade_without_offsite_or_wrong_sha_does_not_stop_app(self):
        demo = Demo(self.root)
        demo.local = False
        demo.cfg["approved_sha"] = "a" * 40
        version = "0.9.0-rc.1-" + "a" * 12
        (self.root / version).mkdir()
        with patch.object(demo, "dc") as dc, patch.object(demo, "target"):
            for sha in ("b" * 40, "a" * 40):
                write(self.root / version / "images.json", {"version": version, "sha": sha})
                with self.assertRaises(SystemExit):
                    demo.deploy(version, False)
            dc.assert_not_called()

    def test_storage_pointer_isolated_on_recovery(self):
        demo = Demo(self.root)
        demo.storage("tt8-recovery-" + "e" * 16)
        self.assertEqual(demo.env["TT_RESTORED"], "true")
        with self.assertRaises(SystemExit):
            demo.storage("tt8-vps")
        demo.storage(None)
        self.assertNotIn("TT_POSTGRES", demo.env)
        self.assertNotIn("TT_DOCUMENTS", demo.env)
        self.assertNotIn("TT_RESTORED", demo.env)

    def test_gate_must_match_exact_restore(self):
        from upgrade import authorize

        demo = Demo(self.root)
        demo.local = False
        with self.assertRaises(SystemExit):
            authorize(demo, {"sha": "a" * 40, "storage": "first"}, seconds=0)

    def test_only_new_empty_history_is_allowed_on_m8_copy(self):
        from archive import verify_migration

        before = {"schema": "0008", "plan_month": "1|original"}
        after = {
            "schema": "0009",
            "plan_month": "1|original",
            "plan_edition": "0|",
            "plan_confirmation": "0|",
            "report_confirmation": "0|",
        }
        verify_migration(before, after)
        for key in after:
            with self.assertRaises(SystemExit):
                verify_migration(before, {**after, key: "1|changed"})
        with self.assertRaises(SystemExit):
            verify_migration(before, before)
