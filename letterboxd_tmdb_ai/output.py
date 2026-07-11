from __future__ import annotations

import json
from pathlib import Path

from .models import Recommendation, TasteProfile


def render_text(profile: TasteProfile, recommendations: list[Recommendation]) -> str:
    lines = [
        "Taste profile",
        f"- movies enriched via API: {profile.enriched_movies}/{profile.total_movies}",
        f"- average Letterboxd rating: {profile.average_rating or 'n/a'}",
        f"- confidence: {round(profile.confidence * 100)}%",
        f"- top genres: {_join_weighted(profile.top_genres)}",
        f"- top keywords: {_join_weighted(profile.top_keywords)}",
        "",
        "Recommendations",
    ]

    for index, item in enumerate(recommendations, start=1):
        year = f" ({item.year})" if item.year else ""
        tmdb = f" [tmdb:{item.tmdb_id}]" if item.tmdb_id else ""
        lines.append(f"{index}. {item.title}{year}{tmdb} - {item.score}/100")
        if item.directors:
            lines.append(f"   Director: {', '.join(item.directors[:2])}")
        if item.genres:
            lines.append(f"   Genres: {', '.join(item.genres[:4])}")
        for reason in item.reasons:
            lines.append(f"   - {reason}")
        if item.plot:
            lines.append(f"   Plot: {_shorten(item.plot)}")

    return "\n".join(lines)


def write_json(path: str | Path, profile: TasteProfile, recommendations: list[Recommendation]) -> None:
    payload = {
        "profile": profile.__dict__,
        "recommendations": [
            {
                "title": item.title,
                "year": item.year,
                "tmdb_id": item.tmdb_id,
                "score": item.score,
                "genres": item.genres,
                "directors": item.directors,
                "tmdb_rating": item.tmdb_rating,
                "reasons": item.reasons,
                "plot": item.plot,
            }
            for item in recommendations
        ],
    }
    Path(path).write_text(json.dumps(payload, indent=2), encoding="utf-8")


def _join_weighted(values: list[tuple[str, float]]) -> str:
    if not values:
        return "n/a"
    return ", ".join(f"{name} ({weight:.2f})" for name, weight in values[:6])


def _shorten(value: str, limit: int = 220) -> str:
    if len(value) <= limit:
        return value
    return value[: limit - 1].rstrip() + "..."
