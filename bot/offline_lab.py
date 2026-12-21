"""Scheduled synthetic checks for the single-process Linux bot. No chat or AI clients."""
import datetime
import json
import logging
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import time

from . import config, lab_plan

_RUNNER = Path(__file__).resolve().parents[1] / "lab" / "run.py"
_MSK = datetime.timezone(datetime.timedelta(hours=3))
_INTERVAL = 600
_START_DELAY = 30
_TIMEOUT = 390  # Two sequential workers with independent 180s limits.
_log = logging.getLogger(__name__)
_status = "ожидание первого запуска"


def status():
    # Read-only. Health checks must never start tests or read a private report.
    return _status


def _check_report(data):
    groups = data["reports"]
    if data["ok"] is not True or [g["mode"] for g in groups] != ["regression", "virtual"]:
        raise ValueError("Incomplete laboratory run")
    for group in groups:
        n = group["executed"]
        if (group["ok"] is not True or type(n) is not int or n <= 0 or group["passed"] != n
                or group["failed"] or group["skipped"] or group["blocked_external_attempts"]):
            raise ValueError("Unsuccessful laboratory run")
    return sum(g["executed"] for g in groups)


def _run_once(plan):
    with tempfile.TemporaryDirectory(prefix="flowerbot-check-") as work:
        report = Path(work) / "report.json"
        # Do not pass .env, Telegram, model credentials, proxy or the live database.
        env = {"HOME": work, "TMPDIR": work, "PATH": os.defpath, "LANG": "C.UTF-8",
               "DB_PATH": ":memory:", "PYTHON_DOTENV_DISABLED": "1", "TZ": "Europe/Moscow"}
        cmd = [sys.executable, "-I", "-B", str(_RUNNER), "--report", str(report),
               "--batch", str(plan.batch)]
        for ident in plan.replay:
            cmd.extend(["--replay", ident])
        if Path("/usr/bin/nice").is_file():
            cmd = ["/usr/bin/nice", "-n", "10", *cmd]
        with subprocess.Popen(cmd, cwd=work, env=env, start_new_session=True,
                              stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                              stderr=subprocess.DEVNULL) as child:
            try:
                code = child.wait(timeout=_TIMEOUT)
            except subprocess.TimeoutExpired:
                # The runner may itself be waiting for a test worker.
                try:
                    os.killpg(child.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                raise
        data = json.loads(report.read_text(encoding="utf-8"))
        if code or data.get("ok") is not True:
            # The local service log gets diagnostic IDs only, never messages or traces.
            failed = [case["id"] for group in data.get("reports", [])
                      for case in group.get("cases", []) if case.get("status") != "pass"]
            _log.warning("Offline lab exit=%d, failed IDs: %r", code, failed[:8])
        # Record failed synthetic cases before propagating a failed run.
        plan.record(data)
        if code:
            raise ValueError("Lab failed")
        return _check_report(data)


def _next_slot(now, opens, closes):
    """First slot at or after now: every ten minutes open, hourly closed."""
    start = datetime.datetime.combine(now.date(), opens, tzinfo=_MSK)
    end = datetime.datetime.combine(now.date(), closes, tzinfo=_MSK)
    if start >= end:
        raise ValueError("Invalid same-day store hours")
    day = datetime.timedelta(days=1)
    for lower, upper, interval in (
        (end - day, start, 3600),
        (start, end, _INTERVAL),
        (end, start + day, 3600),
    ):
        step = datetime.timedelta(seconds=interval)
        elapsed = max(now - lower, datetime.timedelta(0))
        whole, remainder = divmod(elapsed, step)
        slot = lower + (whole + bool(remainder)) * step
        if slot < upper:
            return slot
    return start + day


def run_hourly():
    """Run sequentially on open and closed cadences (legacy entrypoint name)."""
    global _status
    try:
        opens = datetime.time.fromisoformat(config.DAY_OPEN)
        closes = datetime.time.fromisoformat(config.DAY_CLOSE)
        if opens >= closes or any(t.tzinfo for t in (opens, closes)):
            raise ValueError("Invalid store hours")
    except (ValueError, TypeError):
        _status = "проверка не запущена: неверные часы работы"
        _log.error("Offline lab could not schedule: invalid store hours")
        return

    now = datetime.datetime.now(_MSK)
    due = _next_slot(now + datetime.timedelta(seconds=_START_DELAY), opens, closes)
    last_result = "ожидание первого запуска"
    while True:
        _status = (f"{last_result} · каждые 10 мин днём, каждый час после закрытия · "
                   f"следующая {due:%d.%m в %H:%M} МСК")
        while (delay := (due - datetime.datetime.now(_MSK)).total_seconds()) > 0:
            time.sleep(min(delay, 600))
        started = datetime.datetime.now(_MSK)
        if started - due >= datetime.timedelta(seconds=_INTERVAL):
            due = _next_slot(started, opens, closes)
            continue
        _status = "идёт проверка"
        try:
            plan = lab_plan.Rotation()
            count = _run_once(plan)
            journeys = sum(lab_plan.parse(i)[0] in ("journey", "dialogue", "mix") for i in plan.fresh)
            result = (f"пройдено {count}/{count} · серия {plan.batch + 1} · "
                      f"вариаций {len(plan.fresh)}, из них цепочек {journeys} · повторов {len(plan.replay)}")
            _log.info("Offline lab passed: %d, batch=%d", count, plan.batch)
        except Exception as exc:
            result = "проверка не пройдена"
            _log.error("Offline lab could not complete: %s", type(exc).__name__)
        now = datetime.datetime.now(_MSK)
        last_result = f"{result} · {now:%d.%m %H:%M} МСК"
        due = _next_slot(max(now, due + datetime.timedelta(microseconds=1)), opens, closes)
