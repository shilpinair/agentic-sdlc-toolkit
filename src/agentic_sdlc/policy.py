"""Policy-as-code: risk tiers decide how strict the gates are.

A marketing microsite and a payments service should not face identical
gates. The policy file is versioned, centrally owned, and reviewed like
code; teams pick a tier, they do not edit the rules locally.

Example policy.json:
{
  "tiers": {
    "low":      {"required_approvals": ["spec", "release"],
                 "max_approval_days": 90, "max_waiver_days": 90,
                 "require_provenance": false, "semantic_mode": "advisory"},
    "standard": {"required_approvals": ["spec", "architecture", "security", "release"],
                 "max_approval_days": 30, "max_waiver_days": 30,
                 "require_provenance": false, "semantic_mode": "advisory"},
    "high":     {"required_approvals": ["spec", "architecture", "security", "release"],
                 "max_approval_days": 14, "max_waiver_days": 14,
                 "require_provenance": true, "semantic_mode": "blocking"},
    "critical": {"required_approvals": ["spec", "architecture", "security", "release"],
                 "max_approval_days": 7, "max_waiver_days": 0,
                 "require_provenance": true, "semantic_mode": "blocking"}
  }
}
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

DEFAULT_POLICY = {
    "tiers": {
        "low": {"required_approvals": ["spec", "release"],
                "max_approval_days": 90, "max_waiver_days": 90,
                "require_provenance": False, "semantic_mode": "advisory"},
        "standard": {"required_approvals": ["spec", "architecture", "security", "release"],
                     "max_approval_days": 30, "max_waiver_days": 30,
                     "require_provenance": False, "semantic_mode": "advisory"},
        "high": {"required_approvals": ["spec", "architecture", "security", "release"],
                 "max_approval_days": 14, "max_waiver_days": 14,
                 "require_provenance": True, "semantic_mode": "blocking"},
        "critical": {"required_approvals": ["spec", "architecture", "security", "release"],
                     "max_approval_days": 7, "max_waiver_days": 0,
                     "require_provenance": True, "semantic_mode": "blocking"},
    }
}


@dataclass
class Policy:
    tier: str = "standard"
    required_approvals: list[str] | None = None
    max_approval_days: int = 30
    max_waiver_days: int = 30
    require_provenance: bool = False
    semantic_mode: str = "advisory"  # advisory | blocking


def load_policy(path: Path | None, tier: str = "standard") -> Policy:
    data = json.loads(path.read_text()) if path and path.exists() else DEFAULT_POLICY
    tiers = data.get("tiers", {})
    if tier not in tiers:
        raise ValueError(f"unknown risk tier {tier!r}; policy defines {sorted(tiers)}")
    cfg = tiers[tier]
    return Policy(
        tier=tier,
        required_approvals=cfg.get("required_approvals"),
        max_approval_days=int(cfg.get("max_approval_days", 30)),
        max_waiver_days=int(cfg.get("max_waiver_days", 30)),
        require_provenance=bool(cfg.get("require_provenance", False)),
        semantic_mode=cfg.get("semantic_mode", "advisory"),
    )
