from __future__ import annotations

import csv
import io
import zipfile
from pathlib import Path

from .models import WatchedMovie
from .text import parse_float, parse_int


def load_letterboxd_export(path: str | Path) -> list[WatchedMovie]:
    """Read the official Letterboxd export zip and merge watched, ratings and diary data."""
    archive_path = Path(path)
    if not archive_path.exists():
        raise FileNotFoundError(f"Letterboxd export not found: {archive_path}")

    with zipfile.ZipFile(archive_path) as archive:
        files = {name: _read_csv(archive, name) for name in archive.namelist() if name.endswith(".csv")}

    watched = files.get("watched.csv", [])
    if not watched:
        raise ValueError("Invalid Letterboxd export: watched.csv is missing or empty.")

    ratings_by_film = _latest_by_film(files.get("ratings.csv", []))
    diary_by_film = _latest_by_film(files.get("diary.csv", []))
    liked_films = {_film_key(row) for row in files.get("likes/films.csv", []) if _film_key(row)}

    movies: list[WatchedMovie] = []
    for row in watched:
        key = _film_key(row)
        rating_row = ratings_by_film.get(key)
        diary_row = diary_by_film.get(key)
        rating = parse_float(_first_present(diary_row, rating_row, key="Rating"))

        movies.append(
            WatchedMovie(
                title=row.get("Name", "").strip(),
                year=parse_int(row.get("Year")),
                rating=rating,
                watched_date=(diary_row or {}).get("Watched Date")
                or _first_present(diary_row, row, rating_row, key="Date"),
                liked=key in liked_films,
                rewatch=(diary_row or {}).get("Rewatch") == "Yes",
                tags=_split_tags((diary_row or {}).get("Tags")),
                letterboxd_uri=row.get("Letterboxd URI") or (rating_row or {}).get("Letterboxd URI"),
            )
        )

    return [movie for movie in movies if movie.title]


def _read_csv(archive: zipfile.ZipFile, name: str) -> list[dict[str, str]]:
    with archive.open(name) as file:
        text = io.TextIOWrapper(file, encoding="utf-8-sig", newline="")
        return list(csv.DictReader(text))


def _latest_by_film(rows: list[dict[str, str]]) -> dict[str, dict[str, str]]:
    latest: dict[str, dict[str, str]] = {}
    for row in rows:
        key = _film_key(row)
        if not key:
            continue
        previous = latest.get(key)
        if previous is None or row.get("Date", "") > previous.get("Date", ""):
            latest[key] = row
    return latest


def _film_key(row: dict[str, str] | None) -> str:
    if not row:
        return ""
    title = row.get("Name", "").strip().lower()
    year = row.get("Year", "").strip()
    return f"{title}|{year}" if title else ""


def _first_present(*rows: dict[str, str] | None, key: str) -> str | None:
    for row in rows:
        if row and row.get(key):
            return row[key]
    return None


def _split_tags(value: str | None) -> tuple[str, ...]:
    if not value:
        return ()
    return tuple(tag.strip() for tag in value.split(",") if tag.strip())
