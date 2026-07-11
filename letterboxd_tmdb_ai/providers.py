from __future__ import annotations

import json
import os
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Protocol

from .models import CandidateMovie, MovieMetadata, WatchedMovie
from .text import normalize_key, parse_float, parse_int, split_genres


class MetadataProvider(Protocol):
    def get_movie(self, title: str, year: int | None = None) -> MovieMetadata | None:
        ...


class TmdbClient:
    """TMDB client used for title matching, metadata enrichment and candidate discovery."""

    def __init__(
        self,
        read_access_token: str | None = None,
        api_key: str | None = None,
        base_url: str | None = None,
        cache_path: str | Path | None = None,
        language: str = "en-US",
        timeout_seconds: int = 12,
    ) -> None:
        self.read_access_token = read_access_token or os.getenv("TMDB_READ_ACCESS_TOKEN")
        self.api_key = api_key or os.getenv("TMDB_API_KEY")
        self.base_url = (base_url or os.getenv("TMDB_BASE_URL") or "https://api.themoviedb.org/3").rstrip("/")
        self.language = language
        self.timeout_seconds = timeout_seconds
        self.cache_path = Path(cache_path or os.getenv("LETTERBOXD_TMDB_AI_CACHE") or ".cache/tmdb.json")
        self.cache: dict[str, dict[str, object] | list[object] | None] = self._load_cache()

        if not self.read_access_token and not self.api_key:
            raise RuntimeError("TMDB is not configured. Add TMDB_READ_ACCESS_TOKEN or TMDB_API_KEY to .env.")

    def get_movie(self, title: str, year: int | None = None) -> MovieMetadata | None:
        match = self.search_movie(title, year)
        if not match:
            return None
        movie_id = _as_int(match.get("id"))
        if movie_id is None:
            return None
        return self.get_movie_by_id(movie_id)

    def search_movie(self, title: str, year: int | None = None) -> dict[str, object] | None:
        cache_key = f"search:{normalize_key(title)}:{year or ''}"
        cached = self.cache.get(cache_key)
        if isinstance(cached, list):
            return _choose_search_result(title, year, cached)
        if cached is None and cache_key in self.cache:
            return None

        params = {"query": title, "include_adult": "false", "language": self.language, "page": "1"}
        if year:
            params["year"] = str(year)

        data = self._request("/search/movie", params)
        results = data.get("results", [])

        if (not isinstance(results, list) or not results) and year:
            data = self._request(
                "/search/movie",
                {"query": title, "include_adult": "false", "language": self.language, "page": "1"},
            )
            results = data.get("results", [])

        if not isinstance(results, list) or not results:
            self.cache[cache_key] = None
            self._save_cache()
            return None

        self.cache[cache_key] = results
        self._save_cache()
        return _choose_search_result(title, year, results)

    def get_movie_by_id(self, movie_id: int) -> MovieMetadata | None:
        cache_key = f"movie:{movie_id}"
        cached = self.cache.get(cache_key)
        if isinstance(cached, dict):
            return _metadata_from_tmdb(cached)
        if cached is None and cache_key in self.cache:
            return None

        data = self._request(
            f"/movie/{movie_id}",
            {"language": self.language, "append_to_response": "credits,keywords"},
        )
        self.cache[cache_key] = data
        self._save_cache()
        return _metadata_from_tmdb(data)

    def get_candidate_catalog(
        self,
        history: list[WatchedMovie],
        max_seed_movies: int = 7,
        recommendations_per_seed: int = 8,
        max_details: int = 40,
    ) -> list[MovieMetadata]:
        seed_movies = sorted(history, key=_seed_weight, reverse=True)[:max_seed_movies]
        seed_ids: list[int] = []
        for movie in seed_movies:
            match = self.search_movie(movie.title, movie.year)
            movie_id = _as_int(match.get("id")) if match else None
            if movie_id is not None:
                seed_ids.append(movie_id)

        summaries: list[dict[str, object]] = []
        for movie_id in seed_ids:
            summaries.extend(self.get_recommendation_summaries(movie_id, recommendations_per_seed))

        watched_keys = {_movie_key(movie.title, movie.year) for movie in history}
        unseen = [
            summary
            for summary in _dedupe_summaries(summaries)
            if _movie_key(str(summary.get("title") or ""), _release_year(summary)) not in watched_keys
        ]

        enriched: list[MovieMetadata] = []
        for summary in unseen[:max_details]:
            movie_id = _as_int(summary.get("id"))
            if movie_id is None:
                continue
            metadata = self.get_movie_by_id(movie_id)
            if metadata:
                enriched.append(metadata)

        return enriched

    def get_recommendation_summaries(self, movie_id: int, limit: int) -> list[dict[str, object]]:
        cache_key = f"recommendations:{movie_id}"
        cached = self.cache.get(cache_key)
        if isinstance(cached, list):
            return [item for item in cached[:limit] if isinstance(item, dict)]

        data = self._request(f"/movie/{movie_id}/recommendations", {"language": self.language, "page": "1"})
        results = data.get("results", [])
        if not isinstance(results, list):
            results = []

        self.cache[cache_key] = results
        self._save_cache()
        return [item for item in results[:limit] if isinstance(item, dict)]

    def _request(self, path: str, params: dict[str, str]) -> dict[str, object]:
        url = f"{self.base_url}{path}?{urllib.parse.urlencode(params)}"
        headers = {"Accept": "application/json"}

        if self.read_access_token:
            headers["Authorization"] = f"Bearer {self.read_access_token}"
        else:
            url = f"{url}&{urllib.parse.urlencode({'api_key': self.api_key or ''})}"

        request = urllib.request.Request(url, headers=headers)

        try:
            with urllib.request.urlopen(request, timeout=self.timeout_seconds) as response:
                payload = response.read().decode("utf-8")
        except urllib.error.HTTPError as exc:
            raise RuntimeError(f"TMDB responded with HTTP {exc.code}.") from exc
        except urllib.error.URLError as exc:
            raise RuntimeError(f"TMDB request failed: {exc}") from exc

        return json.loads(payload)

    def _load_cache(self) -> dict[str, dict[str, object] | list[object] | None]:
        if not self.cache_path.exists():
            return {}
        try:
            return json.loads(self.cache_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            return {}

    def _save_cache(self) -> None:
        self.cache_path.parent.mkdir(parents=True, exist_ok=True)
        self.cache_path.write_text(json.dumps(self.cache, indent=2, sort_keys=True), encoding="utf-8")


class StaticMetadataProvider:
    """Test and demo provider that returns already-known metadata without network calls."""

    def __init__(self, movies: list[MovieMetadata]) -> None:
        self.movies = {self._key(movie.title, movie.year): movie for movie in movies}
        self.by_title = {movie.title.lower(): movie for movie in movies}

    def get_movie(self, title: str, year: int | None = None) -> MovieMetadata | None:
        return self.movies.get(self._key(title, year)) or self.by_title.get(title.lower())

    @staticmethod
    def _key(title: str, year: int | None) -> str:
        return f"{title.lower()}:{year or ''}"


def enrich_history(provider: MetadataProvider, history: list[WatchedMovie]) -> dict[WatchedMovie, MovieMetadata]:
    enriched: dict[WatchedMovie, MovieMetadata] = {}
    for movie in history:
        metadata = provider.get_movie(movie.title, movie.year)
        if metadata:
            enriched[movie] = metadata
    return enriched


def enrich_candidates(provider: MetadataProvider, candidates: list[CandidateMovie]) -> list[MovieMetadata]:
    enriched: list[MovieMetadata] = []
    seen_ids: set[int | str] = set()
    for candidate in candidates:
        metadata = provider.get_movie(candidate.title, candidate.year)
        if not metadata:
            continue

        key: int | str = metadata.tmdb_id or f"{metadata.title.lower()}:{metadata.year or ''}"
        if key not in seen_ids:
            enriched.append(metadata)
            seen_ids.add(key)

    return enriched


def _metadata_from_tmdb(data: dict[str, object]) -> MovieMetadata:
    credits = data.get("credits") if isinstance(data.get("credits"), dict) else {}
    crew = credits.get("crew", []) if isinstance(credits, dict) else []
    cast = credits.get("cast", []) if isinstance(credits, dict) else []
    keywords_payload = data.get("keywords") if isinstance(data.get("keywords"), dict) else {}
    keywords = keywords_payload.get("keywords", []) if isinstance(keywords_payload, dict) else []

    return MovieMetadata(
        tmdb_id=_as_int(data.get("id")),
        title=str(data.get("title") or data.get("original_title") or "Untitled"),
        year=parse_int(str(data.get("release_date") or "")),
        genres=tuple(
            str(genre.get("name"))
            for genre in data.get("genres", [])
            if isinstance(genre, dict) and genre.get("name")
        )
        or split_genres(str(data.get("genre_names", ""))),
        directors=_crew_names(crew, {"Director"}),
        writers=_crew_names(crew, {"Writer", "Screenplay", "Story"}),
        actors=tuple(
            str(person.get("name"))
            for person in cast[:5]
            if isinstance(person, dict) and person.get("name")
        ),
        keywords=tuple(
            str(item.get("name"))
            for item in keywords[:12]
            if isinstance(item, dict) and item.get("name")
        ),
        plot=str(data.get("overview") or ""),
        tmdb_rating=parse_float(str(data.get("vote_average") or "")),
        tmdb_votes=_as_int(data.get("vote_count")),
        popularity=parse_float(str(data.get("popularity") or "")),
        runtime_minutes=_as_int(data.get("runtime")),
        source="tmdb",
    )


def _choose_search_result(title: str, year: int | None, results: list[object]) -> dict[str, object] | None:
    usable = [item for item in results if isinstance(item, dict)]
    if not usable:
        return None

    wanted_title = normalize_key(title)

    def score(item: dict[str, object]) -> tuple[int, float, float]:
        item_title = normalize_key(str(item.get("title") or item.get("original_title") or ""))
        item_year = _release_year(item)
        title_score = 2 if item_title == wanted_title else 1 if wanted_title in item_title or item_title in wanted_title else 0
        year_score = 1 if year and item_year == year else 0
        popularity = float(item.get("popularity") or 0)
        vote_average = float(item.get("vote_average") or 0)
        return title_score + year_score, popularity, vote_average

    return max(usable, key=score)


def _crew_names(crew: object, jobs: set[str]) -> tuple[str, ...]:
    if not isinstance(crew, list):
        return ()
    names = []
    for person in crew:
        if not isinstance(person, dict):
            continue
        if person.get("job") in jobs and person.get("name"):
            name = str(person["name"])
            if name not in names:
                names.append(name)
    return tuple(names[:5])


def _dedupe_summaries(summaries: list[dict[str, object]]) -> list[dict[str, object]]:
    by_id: dict[int, dict[str, object]] = {}
    for summary in summaries:
        movie_id = _as_int(summary.get("id"))
        if movie_id is None:
            continue
        previous = by_id.get(movie_id)
        if previous is None or float(summary.get("popularity") or 0) > float(previous.get("popularity") or 0):
            by_id[movie_id] = summary
    return sorted(
        by_id.values(),
        key=lambda item: (float(item.get("popularity") or 0), float(item.get("vote_average") or 0)),
        reverse=True,
    )


def _seed_weight(movie: WatchedMovie) -> float:
    rating = movie.rating if movie.rating is not None else 3.25
    return rating / 5 + (0.18 if movie.liked else 0.0) + (0.08 if movie.rewatch else 0.0)


def _movie_key(title: str, year: int | None) -> str:
    return f"{normalize_key(title)}:{year or ''}"


def _release_year(summary: dict[str, object]) -> int | None:
    return parse_int(str(summary.get("release_date") or ""))


def _as_int(value: object) -> int | None:
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        return int(value)
    if isinstance(value, str) and value.isdigit():
        return int(value)
    return None
