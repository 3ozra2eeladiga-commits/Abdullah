"""No scheduler is started during discovery. The real workers are tested by lab/run.py."""
import datetime
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

os.environ["DB_PATH"] = ":memory:"
os.environ["PYTHON_DOTENV_DISABLED"] = "1"
from bot import app, lab_plan, offline_lab as lab


def complete_report(plan=None):
    data = {"ok": True, "reports": [
        {"mode": name, "executed": n, "passed": n, "ok": True, "failed": 0, "skipped": 0,
         "blocked_external_attempts": 0} for name, n in (("regression", 7), ("virtual", 3))]}
    if plan:
        group = data["reports"][1]
        group["cases"] = [{"id": name, "status": "pass"} for name in plan.fresh + plan.replay]
        group["passed"] = group["executed"] = 3 + len(group["cases"])
    return data


class StopLoop(BaseException):
    pass


class OfflineLabTests(unittest.TestCase):
    def setUp(self):
        work = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.object(lab_plan, "STATE", Path(work) / "lab.json"))
        self.plan = lab_plan.Rotation()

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
            self.assertEqual(cmd[cmd.index("--batch") + 1], "0")
            self.report.write_text(json.dumps(complete_report(self.plan)), encoding="utf-8")
            return child

        with patch.dict(os.environ, TELEGRAM_TOKEN="fake", YANDEX_API_KEY="fake"), \
                patch.object(lab.subprocess, "Popen") as launch:
            child = launch.return_value
            child.__enter__.return_value.wait.return_value = 0
            launch.side_effect = finish
            self.assertEqual(lab._run_once(self.plan), 10 + lab_plan.BATCH_SIZE)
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
                patch.object(Path, "read_text", return_value=json.dumps(complete_report(self.plan))):
            launch.return_value.__enter__.return_value.wait.return_value = 1
            with self.assertRaises(ValueError):
                lab._run_once(self.plan)

    def test_timeout_stops_only_own_process_group(self):
        with patch.object(lab.subprocess, "Popen") as launch, \
                patch.object(lab.os, "killpg", create=True) as kill, \
                patch.object(lab.signal, "SIGKILL", 9, create=True):
            process = launch.return_value.__enter__.return_value
            process.pid = 12345
            process.wait.side_effect = subprocess.TimeoutExpired("lab", 390)
            with self.assertRaises(subprocess.TimeoutExpired):
                lab._run_once(self.plan)
            kill.assert_called_once_with(12345, lab.signal.SIGKILL)

    def test_slots_across_opening_and_closing(self):
        day = datetime.datetime(2026, 12, 21, tzinfo=lab._MSK)
        for hour, minute, expected in (
            (6, 1, "07:00"), (7, 1, "07:30"), (7, 30, "07:30"),
            (7, 31, "07:40"), (21, 59, "22:00"), (22, 1, "23:00"),
            (23, 1, "00:00"),
        ):
            with self.subTest(hour=hour, minute=minute):
                now = day.replace(hour=hour, minute=minute)
                slot = lab._next_slot(now, datetime.time(7, 30), datetime.time(22))
                self.assertGreaterEqual(slot, now)
                self.assertEqual(slot.strftime("%H:%M"), expected)

    def test_daytime_retry_after_failure_and_no_private_details(self):
        sleeps = []
        states = []
        now = datetime.datetime(2026, 12, 21, 9, 59, 30, tzinfo=lab._MSK)

        class Clock(datetime.datetime):
            @classmethod
            def now(cls, tz=None):
                return now.astimezone(tz)

        def wait(seconds):
            nonlocal now
            sleeps.append(seconds)
            states.append(lab.status())
            if len(sleeps) == 3:
                raise StopLoop()
            now += datetime.timedelta(seconds=seconds)

        def check(plan):
            nonlocal now
            if len(sleeps) == 1:
                now += datetime.timedelta(seconds=5)
                raise RuntimeError("private")
            now += datetime.timedelta(seconds=9)
            return 10

        with patch.object(lab, "_status", "waiting"), \
                patch.object(lab.config, "DAY_OPEN", "07:30"), \
                patch.object(lab.config, "DAY_CLOSE", "22:00"), \
                patch.object(lab.time, "sleep", side_effect=wait), \
                patch.object(lab.datetime, "datetime", Clock), \
                patch.object(lab, "_run_once", side_effect=check) as run:
            with self.assertRaises(StopLoop):
                lab.run_hourly()
            self.assertEqual(run.call_count, 2)
        self.assertEqual(sleeps, [30, 595, 591])
        self.assertIn("не пройдена", states[1])
        self.assertNotIn("private", states[1])
        self.assertIn("10/10", states[2])
        self.assertIn("вариаций 512, из них цепочек 192", states[2])
        self.assertIn("МСК", states[2])

    def test_health_is_read_only(self):
        with patch.object(lab, "_status", "пройдено 10/10"), patch.object(lab, "_run_once") as run, \
                patch.object(app.sys, "platform", "linux"):
            for _ in range(2):
                self.assertIn("пройдено 10/10", app.health())
            run.assert_not_called()

    def test_batch_is_deterministic_and_changes_across_restart(self):
        plan = self.plan
        self.assertEqual(len(plan.fresh), len(set(plan.fresh)))
        self.assertEqual(plan.fresh, lab_plan.batch_ids(0))
        self.assertEqual(len(plan.fresh), 512)
        self.assertEqual({lab_plan.parse(i)[0] for i in plan.fresh}, set(lab_plan.FAMILIES))
        plan.record(complete_report(plan))
        other = lab_plan.Rotation()
        self.assertEqual(other.batch, 1)
        self.assertTrue(set(other.fresh).isdisjoint(plan.fresh))
        self.assertEqual(other.replay, [])

    def test_delivery_paths_vary_across_runs(self):
        from lab.dialogue_cases import delivery_path, REQUEST
        paths = [delivery_path(i) for i in range(32 * 300)]
        self.assertEqual(len(set(paths)), len(paths))
        for start in range(0, len(paths), 32):
            batch = paths[start:start + 32]
            self.assertEqual({p[0] for p in batch}, set(REQUEST))
            self.assertEqual({p[3] for p in batch}, set(range(4)))

    def test_journeys_change_actions_not_only_ids(self):
        from lab.journey_cases import path, GIFT, PICKUP
        seen = set()
        for batch in range(24):
            seeds = [n for family, n in map(lab_plan.parse, lab_plan.batch_ids(batch))
                     if family == "journey"]
            self.assertEqual(len(seeds), 64)
            for n in seeds:
                steps = path(n)
                self.assertEqual(len(steps), 7)
                self.assertTrue(set(steps) <= set(GIFT if n % 2 else PICKUP))
                self.assertTrue(all(a != b for a, b in zip(steps, steps[1:])))
                self.assertNotIn((n % 2, steps), seen)
                seen.add((n % 2, steps))
        self.assertEqual(path(0), path(lab_plan.parse("v1_journey_00000000")[1]))

    def test_upgrade_preserves_old_replays_and_new_failures(self):
        lab_plan.STATE.write_text(json.dumps({"batch": 8, "remember": ["v1_time_00000001"],
                                              "cursor": 0}), encoding="utf-8")
        plan = lab_plan.Rotation()
        self.assertEqual(plan.replay, ["v1_time_00000001"])
        report = complete_report(plan)
        failed = next(c for c in report["reports"][1]["cases"] if c["id"].startswith("v1_journey_"))
        failed["status"] = "fail"
        with self.assertRaises(ValueError):
            plan.record(report)
        after = lab_plan.Rotation()
        self.assertEqual(after.batch, 9)
        self.assertCountEqual(after.replay, ["v1_time_00000001", failed["id"]])

    def test_failed_seed_replayed_even_after_success_without_persisting_text(self):
        data = complete_report(self.plan)
        cases = data["reports"][1]["cases"]
        data["ok"] = False
        for c, status in zip(cases, ("error", "fail")):
            c.update(status=status, detail="private synthetic text")
        with self.assertRaises(ValueError):
            self.plan.record(data)
        self.assertNotIn("private", lab_plan.STATE.read_text())
        other = lab_plan.Rotation()
        self.assertEqual(other.replay, self.plan.fresh[:2])
        other.record(complete_report(other))
        self.assertEqual(lab_plan.Rotation().replay, other.replay)

    def test_replay_is_bounded_and_round_robin(self):
        data = complete_report(self.plan)
        for c in data["reports"][1]["cases"]:
            c["status"] = "fail"
        with self.assertRaises(ValueError):
            self.plan.record(data)
        repeats = set()
        for _ in range((len(self.plan.fresh) + lab_plan.REPLAY_LIMIT - 1) // lab_plan.REPLAY_LIMIT):
            plan = lab_plan.Rotation()
            self.assertEqual(len(plan.replay), lab_plan.REPLAY_LIMIT)
            repeats.update(plan.replay)
            plan.record(complete_report(plan))
        self.assertEqual(repeats, set(self.plan.fresh))

    def test_untrusted_or_missing_id_does_not_advance(self):
        for bad in ("v1_world_test", "v2_world_00000000", "v1_other_00000000",
                    "v1_time_-0000001", "v1_time_100000000", "--report"):
            with self.assertRaises(ValueError):
                lab_plan.parse(bad)
        data = complete_report(self.plan)
        cases = data["reports"][1]["cases"]
        cases[0] = cases[1]
        with self.assertRaises(ValueError):
            self.plan.record(data)
        self.assertFalse(lab_plan.STATE.exists())

    def test_interrupted_write_preserves_previous_state(self):
        self.plan.record(complete_report(self.plan))
        plan = lab_plan.Rotation()
        with patch.object(os, "replace", side_effect=OSError("disk full")):
            with self.assertRaises(OSError):
                plan.record(complete_report(plan))
        self.assertEqual(lab_plan.Rotation().batch, plan.batch)
        self.assertEqual(list(lab_plan.STATE.parent.iterdir()), [lab_plan.STATE])
