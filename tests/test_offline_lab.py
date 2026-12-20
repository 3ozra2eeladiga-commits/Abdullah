"""No scheduler is started during discovery. The real workers are tested by lab/run.py."""
import json
import os
from pathlib import Path
import subprocess
import unittest
from unittest.mock import patch

os.environ["DB_PATH"] = ":memory:"
os.environ["PYTHON_DOTENV_DISABLED"] = "1"
from bot import app, offline_lab as lab


def complete_report():
    return {"ok": True, "reports": [
        {"mode": name, "executed": n, "passed": n, "ok": True, "failed": 0, "skipped": 0,
         "blocked_external_attempts": 0} for name, n in (("regression", 7), ("virtual", 3))]}


class StopLoop(BaseException):
    pass


class OfflineLabTests(unittest.TestCase):
    def test_isolated_child_and_cleanup(self):
        def finish(cmd, **opts):
            env = opts["env"]
            self.assertNotIn("TELEGRAM_TOKEN", env)
            self.assertNotIn("YANDEX_API_KEY", env)
            self.assertEqual(env["DB_PATH"], ":memory:")
            self.assertEqual(env["PYTHON_DOTENV_DISABLED"], "1")
            self.assertEqual(env["HOME"], opts["cwd"])
            self.assertEqual(opts["stdin"], subprocess.DEVNULL)
            self.assertTrue(opts["start_new_session"])
            self.assertIn("-I", cmd)
            self.assertNotIn("--scenario", cmd)
            self.assertNotIn("qa_shopper", str(cmd))
            self.report = Path(cmd[cmd.index("--report") + 1])
            self.assertEqual(self.report.parent, Path(opts["cwd"]))
            self.report.write_text(json.dumps(complete_report()), encoding="utf-8")
            return child

        with patch.dict(os.environ, TELEGRAM_TOKEN="fake", YANDEX_API_KEY="fake"), \
                patch.object(lab.subprocess, "Popen") as launch:
            child = launch.return_value
            child.__enter__.return_value.wait.return_value = 0
            launch.side_effect = finish
            self.assertEqual(lab._run_once(), 10)
            self.assertFalse(self.report.exists())

    def test_incomplete_report_is_not_success(self):
        for changes in ({"mode": "other"}, {"ok": False}, {"failed": 1}, {"skipped": 1},
                        {"executed": 0, "passed": 0}, {"passed": 2}, {"blocked_external_attempts": 1}):
            with self.subTest(changes=changes):
                data = complete_report()
                data["reports"][1].update(changes)
                with self.assertRaises(ValueError):
                    lab._check_report(data)
        data = complete_report()
        data["reports"].pop()
        with self.assertRaises(ValueError):
            lab._check_report(data)
        data = complete_report()
        data["ok"] = False
        with self.assertRaises(ValueError):
            lab._check_report(data)

    def test_exit_code_overrides_report(self):
        with patch.object(lab.subprocess, "Popen") as launch, \
                patch.object(Path, "read_text", return_value=json.dumps(complete_report())):
            launch.return_value.__enter__.return_value.wait.return_value = 1
            with self.assertRaises(ValueError):
                lab._run_once()

    def test_timeout_stops_only_own_process_group(self):
        with patch.object(lab.subprocess, "Popen") as launch, \
                patch.object(lab.os, "killpg", create=True) as kill, \
                patch.object(lab.signal, "SIGKILL", 9, create=True):
            process = launch.return_value.__enter__.return_value
            process.pid = 12345
            process.wait.side_effect = subprocess.TimeoutExpired("lab", 390)
            with self.assertRaises(subprocess.TimeoutExpired):
                lab._run_once()
            kill.assert_called_once_with(12345, lab.signal.SIGKILL)

    def test_hourly_after_failure_and_no_private_details(self):
        sleeps = []
        states = []

        def wait(seconds):
            sleeps.append(seconds)
            states.append(lab.status())
            if len(sleeps) == 3:
                raise StopLoop()

        with patch.object(lab, "_status", "waiting"), \
                patch.object(lab.time, "sleep", side_effect=wait), \
                patch.object(lab.time, "monotonic", side_effect=[100, 105, 3700, 3709]), \
                patch.object(lab, "_run_once", side_effect=[RuntimeError("private"), 10]) as run:
            with self.assertRaises(StopLoop):
                lab.run_hourly()
            self.assertEqual(run.call_count, 2)
        self.assertEqual(sleeps, [30, 3595, 3591])
        self.assertIn("не пройдена", states[1])
        self.assertNotIn("private", states[1])
        self.assertIn("10/10", states[2])
        self.assertIn("МСК", states[2])

    def test_health_is_read_only(self):
        with patch.object(lab, "_status", "пройдено 10/10"), patch.object(lab, "_run_once") as run, \
                patch.object(app.sys, "platform", "linux"):
            for _ in range(2):
                self.assertIn("пройдено 10/10", app.health())
            run.assert_not_called()
