"""Shared-battletome config: armies whose enhancements cite a battletome named differently.

Faction headings are printed in capitals; the display name normally comes from a matching
"Battletome: <name>" source (ADR 0003). Some armies share one battletome (Ironjawz and
Kruleboyz cite "Battletome: Orruk Warclans"), so config/army_names.json lists them, each
entry with a source citation.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

DEFAULT_CONFIG = Path(__file__).resolve().parents[3] / "config" / "army_names.json"


@dataclass(frozen=True)
class SharedBattletome:
    source: str  # e.g. "Battletome: Orruk Warclans"
    armies: tuple[str, ...]  # display names, e.g. ("Ironjawz", "Kruleboyz")
    citation: str


def load_shared_battletomes(path: Path = DEFAULT_CONFIG) -> list[SharedBattletome]:
    with path.open(encoding="utf-8") as handle:
        data = json.load(handle)
    entries: list[SharedBattletome] = []
    for index, raw in enumerate(data.get("shared_battletomes", [])):
        entry = SharedBattletome(
            source=str(raw.get("source", "")).strip(),
            armies=tuple(str(a).strip() for a in raw.get("armies", [])),
            citation=str(raw.get("citation", "")).strip(),
        )
        if not entry.source or not entry.armies or not all(entry.armies):
            raise ValueError(f"{path.name} entry {index + 1}: source and armies are required")
        if not entry.citation:
            raise ValueError(f"{path.name} entry {index + 1}: a source citation is required")
        entries.append(entry)
    return entries
