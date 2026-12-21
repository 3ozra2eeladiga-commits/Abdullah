"""Hourly synthetic checks for the single-process Linux bot. No chat or AI clients."""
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

from . import lab_plan

_RUNNER = Path(__file__).resolve().parents[1] / "lab" / "run.py"
_MSK = datetime.timezone(datetime.timedelta(hours=3))
_INTERVAL = 3600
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


def run_hourly():
    """Run sequentially, starting after bot startup. Failure never stops the bot."""
    global _status
    time.sleep(_START_DELAY)
    while True:
        started = time.monotonic()
        _status = "идёт проверка"
        try:
            plan = lab_plan.Rotation()
            count = _run_once(plan)
            journeys = sum(lab_plan.parse(i)[0] == "journey" for i in plan.fresh)
            result = (f"пройдено {count}/{count} · серия {plan.batch + 1} · "
                      f"вариаций {len(plan.fresh)}, из них цепочек {journeys} · повторов {len(plan.replay)}")
            _log.info("Offline lab passed: %d, batch=%d", count, plan.batch)
        except Exception as exc:
            result = "проверка не пройдена"
            _log.error("Offline lab could not complete: %s", type(exc).__name__)
        delay = max(1, _INTERVAL - (time.monotonic() - started))
        now = datetime.datetime.now(_MSK)
        due = now + datetime.timedelta(seconds=delay)
        _status = f"{result} · {now:%d.%m %H:%M} МСК · следующая в {due:%H:%M} МСК"
        time.sleep(delay)
