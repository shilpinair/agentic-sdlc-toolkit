"""Parse a Markdown product spec (PRFAQ-style) into structured data.

The spec format is intentionally plain Markdown so humans and AI agents can
both author and review it. Expected sections (## headings, case-insensitive):

    ## Problem
    ## Customer
    ## Goals
    ## Non-Goals
    ## Requirements      (bulleted; prefix each with a stable ID you assign,
                          e.g. "- REQ-001: ..."; IDs are never renumbered or reused)
    ## Success Metrics
    ## Risks
    ## Open Questions
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field

REQUIRED_SECTIONS = [
    "problem",
    "customer",
    "goals",
    "non-goals",
    "requirements",
    "success metrics",
    "risks",
]

_HEADING = re.compile(r"^#{1,3}\s+(.*?)\s*$")
_BULLET = re.compile(r"^\s*[-*]\s+(.*\S)\s*$")


@dataclass
class Requirement:
    id: str
    text: str


@dataclass
class Spec:
    title: str = ""
    sections: dict[str, str] = field(default_factory=dict)
    requirements: list[Requirement] = field(default_factory=list)
    source_hash: str = ""  # SHA-256 of the raw spec; approvals bind to this
    duplicate_ids: list[str] = field(default_factory=list)

    def section(self, name: str) -> str:
        return self.sections.get(name.lower(), "").strip()

    def bullets(self, name: str) -> list[str]:
        out = []
        for line in self.section(name).splitlines():
            m = _BULLET.match(line)
            if m:
                out.append(m.group(1).strip())
        return out

    def missing_sections(self) -> list[str]:
        return [s for s in REQUIRED_SECTIONS if not self.section(s)]

    def full_text(self) -> str:
        return "\n".join(self.sections.values()).lower()


def parse_spec(markdown: str) -> Spec:
    spec = Spec(source_hash=hashlib.sha256(markdown.encode("utf-8")).hexdigest())
    current: str | None = None
    buffer: list[str] = []

    def flush() -> None:
        if current is not None:
            spec.sections[current] = "\n".join(buffer).strip()

    for line in markdown.splitlines():
        heading = _HEADING.match(line)
        if heading:
            name = heading.group(1).strip()
            if line.startswith("# ") and not spec.title:
                spec.title = name
                continue
            flush()
            current = name.lower()
            buffer = []
        elif current is not None:
            buffer.append(line)
    flush()

    # Stable IDs: an author-assigned "REQ-xxx:" prefix is preserved forever,
    # so inserting a requirement never renumbers the others. Unnumbered
    # bullets get the next unused number (convenient for drafts; assign
    # explicit IDs before the spec gate).
    bullets = spec.bullets("requirements")
    explicit = [m.group(1) for b in bullets
                if (m := re.match(r"^(REQ-\d+)\s*[:.-]\s*", b))]
    seen: set[str] = set()
    for rid in explicit:
        if rid in seen and rid not in spec.duplicate_ids:
            spec.duplicate_ids.append(rid)
        seen.add(rid)
    next_number = 1
    for text in bullets:
        match = re.match(r"^(REQ-\d+)\s*[:.-]\s*(.*)$", text)
        if match:
            spec.requirements.append(Requirement(id=match.group(1), text=match.group(2)))
        else:
            while f"REQ-{next_number:03d}" in seen:
                next_number += 1
            rid = f"REQ-{next_number:03d}"
            seen.add(rid)
            next_number += 1
            spec.requirements.append(Requirement(id=rid, text=text))
    return spec
