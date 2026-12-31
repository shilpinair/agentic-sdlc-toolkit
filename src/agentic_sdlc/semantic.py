"""Advisory semantic checks for requirement quality.

The deterministic gates catch structural problems; this layer catches
*smells* — requirements that are grammatical but untestable, ambiguous, or
compound. It is deliberately heuristic and dependency-free: findings are
advisory by default and only block when policy says so. Quality is measured
against the labeled eval set in evals/spec_quality.jsonl (see
evals/run_eval.py); do not add a rule without checking its effect there.
"""

from __future__ import annotations

import re

from .gates import GateResult
from .spec import Requirement, Spec

_MODAL = re.compile(r"\b(shall|must|will|should)\b", re.I)
_PASSIVE = re.compile(r"\b(is|are|was|were|be|been)\s+\w+(ed|en)\b", re.I)
_UNTESTABLE = re.compile(
    r"\b(ensure|support|handle|manage|provide|enable|facilitate|leverage)\b", re.I)
_PRONOUN = re.compile(r"^(it|they|this|that)\b", re.I)
_NUMBER = re.compile(r"\d")


def requirement_smells(req: Requirement) -> list[str]:
    text = req.text
    smells = []
    if not _MODAL.search(text):
        smells.append("no modal verb (shall/must) — who is obligated to do what?")
    if _PASSIVE.search(text) and not _MODAL.search(text):
        smells.append("passive construction with no actor")
    if _UNTESTABLE.search(text) and not _NUMBER.search(text):
        verb = _UNTESTABLE.search(text).group(1).lower()
        smells.append(f"untestable verb '{verb}' with no measurable bound")
    conjunctions = len(re.findall(r"\b(and|or)\b", text, re.I))
    if conjunctions >= 3:
        smells.append(f"{conjunctions} conjunctions — likely several requirements in one; split it")
    if _PRONOUN.search(text):
        smells.append("starts with an ambiguous pronoun — name the actor/system")
    if re.search(r"\b(appropriate|reasonable|sufficient|adequate|proper)\b", text, re.I) \
            and not _NUMBER.search(text):
        smells.append("subjective qualifier with no measurable bound")
    return smells


def check_semantic(spec: Spec, mode: str = "advisory") -> GateResult:
    findings = [(req.id, smell) for req in spec.requirements
                for smell in requirement_smells(req)]
    if not findings:
        return GateResult("Semantic review (advisory)", True,
                          [f"No requirement smells detected in {len(spec.requirements)} requirements"])
    details = [f"{rid}: {smell}" for rid, smell in findings]
    if mode == "blocking":
        return GateResult("Semantic review", False, details)
    return GateResult("Semantic review (advisory)", True,
                      details + ["Advisory only under current policy; "
                                 "a human should still read these"])
