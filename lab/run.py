"""Offline laboratory. Run from a trusted checkout: python lab/run.py."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import site
import subprocess
import sys
import tempfile
import time
import unittest

ROOT = Path(__file__).resolve().parents[1]
SHOP_FILES = ("shop.json", "shop_info.md", "ai_model.txt")


def snapshot(target: Path) -> str:
    """Copy only source and known public fixtures, never .env, secret.json or customer DBs."""
    manifest = hashlib.sha256()
    files = [*ROOT.glob("bot/*.py"), *ROOT.glob("tests/test_*.py"),
             *ROOT.glob("lab/*.py"), *(ROOT / "shop" / f for f in SHOP_FILES)]
    if not (ROOT / "bot/brain.py").is_file() or not (ROOT / "tests/test_flower_checkout.py").is_file():
        raise RuntimeError("Run from complete bot checkout")
    for p in sorted(files):
        if p.is_symlink() or not p.is_file():
            raise RuntimeError(f"Unexpected source entry: {p.name}")
        rel = p.relative_to(ROOT)
        data = p.read_bytes()
        manifest.update(str(rel).encode() + b"\0" + hashlib.sha256(data).digest())
        dest = target / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
    # Fonts are static public resources required by some image paths.
    for p in sorted((ROOT / "bot/fonts").glob("*")):
        if p.is_file() and not p.is_symlink() and p.suffix.lower() in {".ttf", ".otf"}:
            dest = target / "bot/fonts" / p.name
            dest.parent.mkdir(parents=True, exist_ok=True)
            data = p.read_bytes()
            dest.write_bytes(data)
            manifest.update(str(p.relative_to(ROOT)).encode() + b"\0" + hashlib.sha256(data).digest())
    return manifest.hexdigest()


class RecordResult(unittest.TextTestResult):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.records = []

    def addSuccess(self, test):
        super().addSuccess(test)
        self.records.append({"id": test.id(), "status": "pass"})

    def addFailure(self, test, err):
        super().addFailure(test, err)
        self.records.append({"id": test.id(), "status": "fail", "detail": str(err[1])[:1000]})

    def addError(self, test, err):
        super().addError(test, err)
        self.records.append({"id": test.id(), "status": "error", "detail": str(err[1])[:1000]})

    def addSkip(self, test, reason):
        super().addSkip(test, reason)
        self.records.append({"id": test.id(), "status": "skip", "detail": reason})

    def addSubTest(self, test, subtest, err):
        super().addSubTest(test, subtest, err)
        if err:
            self.records.append({"id": subtest.id(), "status": "fail", "detail": str(err[1])[:1000]})

    def addExpectedFailure(self, test, err):
        super().addExpectedFailure(test, err)
        self.records.append({"id": test.id(), "status": "skip", "detail": "expected failure"})

    def addUnexpectedSuccess(self, test):
        super().addUnexpectedSuccess(test)
        self.records.append({"id": test.id(), "status": "fail", "detail": "unexpected success"})


def worker(mode: str, pattern: str, user_site: str):
    """The subprocess has no inherited credentials; block network/DB access before imports."""
    blocked = []
    def audit(event, args):
        if event == "socket.bind" and args[1] == ("::1", 0):
            return  # urllib3 checks IPv6 support on local loopback; no connection
        if event in {"socket.connect", "socket.getaddrinfo", "socket.gethostbyname",
                     "socket.gethostbyname_ex", "socket.gethostbyaddr", "socket.getnameinfo",
                     "socket.sendto", "socket.sendmsg", "socket.bind"}:
            blocked.append(event)
            raise PermissionError("External network forbidden in Dana laboratory")
        if event == "sqlite3.connect" and str(args[0]) != ":memory:":
            blocked.append(event)
            raise PermissionError("Persistent database forbidden in Dana laboratory")
        if event in {"subprocess.Popen", "os.system", "os.exec", "os.posix_spawn", "os.fork",
                     "pty.spawn", "os.spawn"}:
            # app._version() tries a harmless git command at import; it handles this refusal.
            raise PermissionError("Child processes forbidden in Dana laboratory")
    sys.addaudithook(audit)
    sys.path.insert(0, str(ROOT))
    if user_site and Path(user_site).is_dir():
        sys.path.append(user_site)  # installed dependencies; no .pth processing
    if os.environ.get("DB_PATH") != ":memory:" or not os.environ.get("PYTHON_DOTENV_DISABLED"):
        raise RuntimeError("Isolation was not configured")
    from bot import config
    if config.DB_PATH != ":memory:":
        raise RuntimeError("Refusing non-memory database")
    for key in ("YANDEX_API_KEY", "GIGACHAT_AUTH_KEY", "ANTHROPIC_API_KEY", "TELEGRAM_TOKEN", "IG_ACCESS_TOKEN"):
        if getattr(config, key, ""):
            raise RuntimeError("Refusing configured credentials")
    start = time.monotonic()
    if mode == "regression":
        suite = unittest.defaultTestLoader.discover(str(ROOT / "tests"), pattern="test_*.py")
    else:
        from lab import scenarios
        filt, batch, replay = json.loads(pattern)
        suite = scenarios.suite(filt)
        if not filt:
            from lab import explore
            suite.addTests(explore.suite(batch, replay))
    result = unittest.TextTestRunner(verbosity=1, resultclass=RecordResult).run(suite)
    report = {"mode": mode, "executed": result.testsRun,
              "passed": sum(x["status"] == "pass" for x in result.records),
              "failed": len(result.failures) + len(result.errors) + len(result.unexpectedSuccesses),
              "skipped": len(result.skipped) + len(result.expectedFailures),
              "blocked_external_attempts": len(blocked),
              "seconds": round(time.monotonic() - start, 3),
              "ok": result.wasSuccessful() and result.testsRun > 0 and not blocked
                    and not result.skipped and not result.expectedFailures,
              "cases": result.records}
    Path("result.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return 0 if report["ok"] else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", type=Path, help="Optional JSON report path")
    parser.add_argument("--scenario", default="", help="Only virtual scenarios containing this ID; regression tests still run")
    parser.add_argument("--batch", type=int, default=0, help="Reproducible generated batch number")
    parser.add_argument("--replay", action="append", default=[], help="Also run this saved synthetic ID")
    args = parser.parse_args()
    if args.scenario and (args.replay or args.batch):
        parser.error("Use --batch or --replay only for a full run")
    selection = json.dumps([args.scenario, args.batch, args.replay])
    reports = []
    with tempfile.TemporaryDirectory(prefix="dana-lab-") as dirname:
        folder = Path(dirname)
        digest = snapshot(folder)
        # Clear *all* inherited environment variables instead of guessing token names.
        env = {"HOME": str(folder), "TMPDIR": str(folder), "PATH": os.defpath,
               "DB_PATH": ":memory:", "SHOP_DIR": "shop", "PYTHON_DOTENV_DISABLED": "1",
               "TZ": "Europe/Moscow", "LANG": "C.UTF-8"}
        for mode in ("regression", "virtual"):
            result_path = folder / "result.json"
            result_path.unlink(missing_ok=True)
            try:
                run = subprocess.run([sys.executable, "-I", "-B", str(folder / "lab/run.py"),
                                      "--worker", mode, selection, site.getusersitepackages()],
                                     cwd=folder, env=env, timeout=180, check=False)
                if result_path.is_file():
                    report = json.loads(result_path.read_text(encoding="utf-8"))
                    if run.returncode != 0:
                        report["ok"] = False
                else:
                    report = {"mode": mode, "ok": False, "error": f"worker exited {run.returncode}"}
            except subprocess.TimeoutExpired:
                report = {"mode": mode, "ok": False, "error": "worker timed out"}
            reports.append(report)
    ok = not args.scenario and all(r.get("ok") for r in reports)
    combined = {"schema": 1, "source_sha256": digest, "ok": ok,
                "batch": None if args.scenario else args.batch, "replay": args.replay,
                "mode": "offline, synthetic only", "reports": reports}
    if args.report:
        args.report.write_text(json.dumps(combined, ensure_ascii=False, indent=2), encoding="utf-8")
    for r in reports:
        print(f"{r['mode']}: {r.get('passed', 0)}/{r.get('executed', 0)} passed; "
              f"blocked external attempts: {r.get('blocked_external_attempts', '?')}; "
              f"{'OK' if r.get('ok') else 'STOP'}")
    print("Release gate: " + ("PASS (offline checks only)" if ok else "STOP — investigate failures or run full suite"))
    # A filtered diagnostic may pass but cannot give a release green light.
    return 0 if ok else (2 if args.scenario and all(r.get("ok") for r in reports) else 1)


if __name__ == "__main__":
    if len(sys.argv) == 5 and sys.argv[1] == "--worker":
        # Invoked only inside the clean temporary snapshot.
        raise SystemExit(worker(sys.argv[2], sys.argv[3], sys.argv[4]))
    raise SystemExit(main())
