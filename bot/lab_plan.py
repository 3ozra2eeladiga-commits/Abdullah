"""Versioned synthetic case IDs. Persistent state has counters and IDs only."""
import json
import os
from pathlib import Path
import tempfile

FAMILIES = ("time", "address", "bouquet", "world", "budget", "journey", "dialogue", "mix")
PER_FAMILY = 64
BATCH_SIZE = len(FAMILIES) * PER_FAMILY
REPLAY_LIMIT = 128
MAX_BATCH = 2 ** 32 // PER_FAMILY
STATE = Path(__file__).resolve().parents[1] / "cache" / "dana-lab-v1.json"


def identify(family, seed):
    if family not in FAMILIES or not 0 <= seed < 2 ** 32:
        raise ValueError("Invalid generator or seed")
    return f"v1_{family}_{seed:08x}"


def parse(case_id):
    version, family, value = case_id.split("_")
    seed = int(value, 16)
    if version != "v1" or identify(family, seed) != case_id:
        raise ValueError("Invalid synthetic case ID")
    return family, seed


def batch_ids(batch):
    if type(batch) is not int or not 0 <= batch < MAX_BATCH:
        raise ValueError("Invalid batch")
    start = batch * PER_FAMILY
    return [identify(family, start + i) for i in range(PER_FAMILY) for family in FAMILIES]


class Rotation:
    def __init__(self):
        try:
            state = json.loads(STATE.read_text(encoding="utf-8"))
        except FileNotFoundError:
            state = {"batch": 0, "remember": [], "cursor": 0}
        self.batch = state["batch"]
        self.fresh = batch_ids(self.batch)
        self.remember = state["remember"]
        self.cursor = state["cursor"]
        if (not isinstance(self.remember, list) or type(self.cursor) is not int
                or not 0 <= self.cursor < max(1, len(self.remember))
                or len(set(self.remember)) != len(self.remember)):
            raise ValueError("Invalid replay state")
        for ident in self.remember:
            parse(ident)
        # Keep every counterexample. Bound hourly cost even during a mass failure.
        ordered = self.remember[self.cursor:] + self.remember[:self.cursor]
        self.replay = ordered[:REPLAY_LIMIT]

    def record(self, data):
        expected = set(self.fresh + self.replay)
        cases = [c for group in data["reports"] for c in group.get("cases", [])
                 if c["id"] in expected]
        if len(cases) != len(expected) or {c["id"] for c in cases} != expected:
            raise ValueError("Missing or repeated generated cases")
        failed = [c["id"] for c in cases if c["status"] in ("fail", "error")]
        remember = list(dict.fromkeys(self.remember + failed))
        cursor = (self.cursor + len(self.replay)) % max(1, len(remember))
        state = {"batch": (self.batch + 1) % MAX_BATCH, "remember": remember, "cursor": cursor}
        STATE.parent.mkdir(parents=True, exist_ok=True)
        tmp = tempfile.NamedTemporaryFile("w", dir=STATE.parent, delete=False, encoding="utf-8")
        try:
            with tmp:
                json.dump(state, tmp, separators=(",", ":"))
                tmp.flush()
                os.fsync(tmp.fileno())
            os.replace(tmp.name, STATE)
        finally:
            Path(tmp.name).unlink(missing_ok=True)
        if any(c["status"] != "pass" for c in cases):
            raise ValueError("Generated checks did not pass")
