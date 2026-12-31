"""Agentic SDLC Toolkit — agents generate, gates verify, humans approve."""

from .gates import GateReport, run_gates
from .generate import plan_artifacts
from .spec import Spec, parse_spec

__version__ = "0.3.0"
__all__ = ["Spec", "parse_spec", "run_gates", "GateReport", "plan_artifacts"]
