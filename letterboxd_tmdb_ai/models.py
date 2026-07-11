from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class WatchedMovie:
    title: str
    year: int | None = None
    rating: float | None = None
    watched_date: str | None = None
    liked: bool = False
    rewatch: bool = False
    tags: tuple[str, ...] = ()
    letterboxd_uri: str | None = None


@dataclass(frozen=True)
class MovieMetadata:
    tmdb_id: int | None
    title: str
    year: int | None = None
    genres: tuple[str, ...] = ()
    directors: tuple[str, ...] = ()
    writers: tuple[str, ...] = ()
    actors: tuple[str, ...] = ()
    keywords: tuple[str, ...] = ()
    plot: str = ""
    tmdb_rating: float | None = None
    tmdb_votes: int | None = None
    popularity: float | None = None
    runtime_minutes: int | None = None
    source: str = "local"


@dataclass(frozen=True)
class CandidateMovie:
    title: str
    year: int | None = None
    reason_seed: str | None = None


@dataclass
class TasteProfile:
    top_genres: list[tuple[str, float]] = field(default_factory=list)
    top_people: list[tuple[str, float]] = field(default_factory=list)
    top_keywords: list[tuple[str, float]] = field(default_factory=list)
    average_rating: float = 0.0
    enriched_movies: int = 0
    total_movies: int = 0
    confidence: float = 0.0


@dataclass(frozen=True)
class Recommendation:
    title: str
    year: int | None
    tmdb_id: int | None
    score: int
    genres: tuple[str, ...]
    directors: tuple[str, ...]
    tmdb_rating: float | None
    reasons: tuple[str, ...]
    plot: str = ""
