from __future__ import annotations

import csv
from pathlib import Path

from .models import CandidateMovie
from .text import parse_int


def load_candidates(path: str | Path) -> list[CandidateMovie]:
    candidate_path = Path(path)
    if not candidate_path.exists():
        raise FileNotFoundError(f"Candidate catalog not found: {candidate_path}")

    with candidate_path.open(encoding="utf-8", newline="") as file:
        rows = csv.DictReader(file)
        candidates = [
            CandidateMovie(
                title=(row.get("title") or row.get("Title") or "").strip(),
                year=parse_int(row.get("year") or row.get("Year")),
                reason_seed=(row.get("seed") or row.get("reason_seed") or "").strip() or None,
            )
            for row in rows
        ]

    return [candidate for candidate in candidates if candidate.title]
