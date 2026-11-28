"""Scorers the runner can call.

The contract for a rubric scorer (the one the new scoring sheet needs) is a function

    score(case: dict, turns: list[dict]) -> dict[str, int | None]     (may be async)

case is suite.payload(case): {"id", "briefing", "items": [{"id", "point", "category", "name", "line", "applies",
"reason"}], "legacyChecklist"}. turns has the shape of store.get_turns: {"index", "role", "text", "atSeconds"}.
The result maps every item id (for example "H01", "H14:sweating") to 1 (demonstrated), 0 (missed) or None (not
applicable). Pass it to the runner as --scorer package.module:function.
"""
from __future__ import annotations

import asyncio
import importlib
import inspect
import random
from types import SimpleNamespace

from . import suite


class Scorer:
    name = "scorer"
    offline = False  # True: no network, no cost
    rubric = True    # False: returns other keys than the rubric items, so only the variance check applies

    async def score(self, case: dict, turns: list[dict], variant: suite.Variant, repeat: int) -> dict:
        raise NotImplementedError


class Oracle(Scorer):
    """The perfect scorer: reads the tags of the variant. Checks the runner and the expectations themselves."""
    name, offline = "oracle", True

    async def score(self, case, turns, variant, repeat):
        return suite.oracle(variant.case, variant.turns)


class NoisyOracle(Scorer):
    """The oracle with each applicable item flipped at a fixed rate: shows what variance looks like in a report."""
    offline = True

    def __init__(self, rate: float = 0.05, seed: int = 0):
        self.rate, self.seed = rate, seed
        self.name = f"noisy-oracle:{rate}"

    async def score(self, case, turns, variant, repeat):
        rng = random.Random(f"{self.seed}/{variant.id}/{repeat}")
        out = suite.oracle(variant.case, variant.turns)
        for item, value in out.items():
            if value is not None and rng.random() < self.rate:
                out[item] = 1 - value
        return out


class Legacy(Scorer):
    """The scorer in app/scoring.py today: per-case checklist (ok/missed) and four 1–5 communication ratings.

    Its keys are "checklist:<name>" and "communication:<category>", not rubric items, so it only runs the
    variance check. It calls Claude: it needs ANTHROPIC_API_KEY and costs money.
    """
    name, rubric = "legacy", False

    async def score(self, case, turns, variant, repeat):
        from app import scoring  # imported late: the offline scorers and the tests need no app config

        result = await scoring.score_roleplay(SimpleNamespace(briefing=case["briefing"],
                                                              checklist=case["legacyChecklist"]), turns)
        out = {f"checklist:{c['name']}": 1 if c["status"] == "ok" else 0 for c in result["checklist"]}
        out.update({f"communication:{c['category']}": c["score"] for c in result["communication"]})
        return out


class Function(Scorer):
    """Any function with the contract above, given as package.module:function."""

    def __init__(self, spec: str):
        module_name, _, attr = spec.partition(":")
        if not module_name or not attr:
            raise ValueError(f"scorer {spec!r}: use package.module:function")
        self.fn = getattr(importlib.import_module(module_name), attr)
        self.name = spec

    async def score(self, case, turns, variant, repeat):
        if inspect.iscoroutinefunction(self.fn):
            result = await self.fn(case, turns)
        else:
            result = await asyncio.to_thread(self.fn, case, turns)
            if inspect.isawaitable(result):
                result = await result
        return dict(result)


def get(spec: str) -> Scorer:
    if spec == "oracle":
        return Oracle()
    if spec == "noisy-oracle" or spec.startswith("noisy-oracle:"):
        rate = float(spec.partition(":")[2] or 0.05)
        return NoisyOracle(rate)
    if spec == "legacy":
        return Legacy()
    return Function(spec)
