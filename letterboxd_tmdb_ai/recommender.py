from __future__ import annotations

import math
from collections import Counter

from .models import MovieMetadata, Recommendation, TasteProfile, WatchedMovie
from .text import add_weight, normalize_key, term_vector, top_items, weighted_cosine


def build_taste_profile(
    history: list[WatchedMovie],
    enriched_history: dict[WatchedMovie, MovieMetadata],
) -> TasteProfile:
    genre_weights: dict[str, float] = {}
    people_weights: dict[str, float] = {}
    keyword_weights: dict[str, float] = {}
    rated = [movie.rating for movie in history if movie.rating is not None]

    for movie, metadata in enriched_history.items():
        affinity = _affinity(movie)
        add_weight(genre_weights, metadata.genres, affinity)
        add_weight(people_weights, _people_features(metadata), affinity * 0.75)

        keyword_text = " ".join([metadata.plot, " ".join(metadata.keywords), " ".join(movie.tags)])
        for keyword, count in term_vector(keyword_text).items():
            keyword_weights[keyword] = keyword_weights.get(keyword, 0.0) + affinity * (1 + math.log(count))

    confidence = _confidence(history_count=len(history), enriched_count=len(enriched_history), rated_count=len(rated))
    average_rating = sum(rated) / len(rated) if rated else 0.0

    return TasteProfile(
        top_genres=top_items(genre_weights),
        top_people=top_items(people_weights),
        top_keywords=top_items(keyword_weights),
        average_rating=round(average_rating, 2),
        enriched_movies=len(enriched_history),
        total_movies=len(history),
        confidence=confidence,
    )


def recommend(
    history: list[WatchedMovie],
    enriched_history: dict[WatchedMovie, MovieMetadata],
    candidates: list[MovieMetadata],
    limit: int = 10,
) -> tuple[TasteProfile, list[Recommendation]]:
    profile = build_taste_profile(history, enriched_history)
    watched_keys = {_movie_key(movie.title, movie.year) for movie in history}
    scored = [
        _score_candidate(candidate, profile)
        for candidate in candidates
        if _movie_key(candidate.title, candidate.year) not in watched_keys
    ]
    return profile, sorted(scored, key=lambda item: (-item.score, item.title))[:limit]


def _score_candidate(candidate: MovieMetadata, profile: TasteProfile) -> Recommendation:
    genre_score = weighted_cosine(_binary_vector(candidate.genres), dict(profile.top_genres))
    people_score = weighted_cosine(_binary_vector(_people_features(candidate)), dict(profile.top_people))
    keyword_score = weighted_cosine(
        term_vector(" ".join([candidate.plot, " ".join(candidate.keywords)])),
        dict(profile.top_keywords),
    )
    quality_score = _quality_prior(candidate)

    raw_score = (
        genre_score * 0.42
        + people_score * 0.18
        + keyword_score * 0.24
        + quality_score * 0.16
    )

    reasons = _reasons(candidate, profile, genre_score, people_score, keyword_score, quality_score)
    return Recommendation(
        title=candidate.title,
        year=candidate.year,
        tmdb_id=candidate.tmdb_id,
        score=round(raw_score * 100),
        genres=candidate.genres,
        directors=candidate.directors,
        tmdb_rating=candidate.tmdb_rating,
        reasons=tuple(reasons),
        plot=candidate.plot,
    )


def _reasons(
    candidate: MovieMetadata,
    profile: TasteProfile,
    genre_score: float,
    people_score: float,
    keyword_score: float,
    quality_score: float,
) -> list[str]:
    reasons: list[str] = []
    genre_matches = _matches(candidate.genres, [name for name, _ in profile.top_genres])
    people_matches = _matches(_people_features(candidate), [name for name, _ in profile.top_people])
    keyword_matches = _matches(
        term_vector(" ".join([candidate.plot, " ".join(candidate.keywords)])).keys(),
        [name for name, _ in profile.top_keywords],
    )

    if genre_matches:
        reasons.append(f"Genre affinity: {', '.join(genre_matches[:3])}")
    if people_matches:
        reasons.append(f"Shared creative signal: {', '.join(people_matches[:2])}")
    if keyword_matches:
        reasons.append(f"Similar story signals: {', '.join(keyword_matches[:4])}")
    if candidate.tmdb_rating and candidate.tmdb_rating >= 7.2:
        reasons.append(f"Strong TMDB audience rating: {candidate.tmdb_rating:g}/10")
    if not reasons:
        strongest = max(
            [
                ("genre", genre_score),
                ("creative people", people_score),
                ("plot language", keyword_score),
                ("TMDB quality prior", quality_score),
            ],
            key=lambda item: item[1],
        )
        reasons.append(f"Exploratory match driven mostly by {strongest[0]}.")

    return reasons


def _affinity(movie: WatchedMovie) -> float:
    rating = movie.rating if movie.rating is not None else 3.25
    base = max(0.15, min(1.25, rating / 4.0))
    like_bonus = 0.18 if movie.liked else 0.0
    rewatch_bonus = 0.1 if movie.rewatch else 0.0
    tag_bonus = min(0.12, len(movie.tags) * 0.02)
    return base + like_bonus + rewatch_bonus + tag_bonus


def _confidence(history_count: int, enriched_count: int, rated_count: int) -> float:
    if history_count == 0:
        return 0.0
    coverage = enriched_count / history_count
    volume = min(1.0, math.log1p(history_count) / math.log(60))
    ratings = min(1.0, rated_count / max(1, history_count))
    return round(0.2 + coverage * 0.45 + volume * 0.25 + ratings * 0.1, 3)


def _people_features(metadata: MovieMetadata) -> tuple[str, ...]:
    return tuple([*metadata.directors, *metadata.writers[:2], *metadata.actors[:3]])


def _binary_vector(values) -> Counter[str]:
    return Counter({value: 1.0 for value in values if value})


def _quality_prior(candidate: MovieMetadata) -> float:
    rating = (candidate.tmdb_rating or 6.0) / 10
    votes = candidate.tmdb_votes or 0
    vote_weight = min(1.0, math.log10(votes + 1) / 6)
    return rating * 0.7 + vote_weight * 0.3


def _matches(values, wanted: list[str]) -> list[str]:
    wanted_keys = {normalize_key(value): value for value in wanted}
    result: list[str] = []
    for value in values:
        key = normalize_key(str(value))
        if key in wanted_keys and wanted_keys[key] not in result:
            result.append(wanted_keys[key])
    return result


def _movie_key(title: str, year: int | None) -> str:
    return f"{normalize_key(title)}:{year or ''}"
