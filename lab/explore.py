"""Deterministic generation and replay inside the isolated virtual worker."""
import unittest

from bot import lab_plan
from lab import address_cases, bouquet_cases, budget_cases, dialogue_cases, journey_cases, mix_cases, time_cases, world_cases
from lab.scenarios import VirtualBuyer


_EXERCISES = {"mix": mix_cases.exercise, "dialogue": dialogue_cases.exercise, "address": address_cases.exercise, "bouquet": bouquet_cases.exercise,
              "time": time_cases.exercise, "world": world_cases.exercise,
              "budget": budget_cases.exercise, "journey": journey_cases.exercise}


class GeneratedBuyer(VirtualBuyer):
    def __init__(self, case_id):
        super().__init__("runTest")
        self.case_id = case_id
        self.family, self.seed = lab_plan.parse(case_id)

    def setUp(self):
        super().setUp()
        self.c = "tgb:lab_" + self.case_id

    def id(self):
        return self.case_id

    def runTest(self):
        _EXERCISES[self.family](self, self.seed)


def suite(batch, replay):
    ids = list(dict.fromkeys(lab_plan.batch_ids(batch) + replay))
    return unittest.TestSuite(GeneratedBuyer(ident) for ident in ids)
