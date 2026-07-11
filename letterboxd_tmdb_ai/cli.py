from __future__ import annotations

import argparse
from pathlib import Path

from .candidates import load_candidates
from .env import load_dotenv
from .letterboxd import load_letterboxd_export
from .output import render_text, write_json
from .providers import TmdbClient, enrich_candidates, enrich_history
from .recommender import recommend

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CANDIDATES = PROJECT_ROOT / "data" / "starter_candidates.csv"


def main(argv: list[str] | None = None) -> None:
    parser = _build_parser()
    args = parser.parse_args(argv)
    load_dotenv(".env")
    load_dotenv(".env.local")

    if args.command == "recommend":
        _recommend(args)
    elif args.command == "inspect-export":
        _inspect_export(args)
    else:
        parser.print_help()


def _recommend(args: argparse.Namespace) -> None:
    provider = TmdbClient(read_access_token=args.read_access_token, api_key=args.api_key)
    history = load_letterboxd_export(args.export_zip)
    enriched_history = enrich_history(provider, history)
    if args.candidates:
        candidates = load_candidates(args.candidates)
        enriched_candidates = enrich_candidates(provider, candidates)
    else:
        enriched_candidates = provider.get_candidate_catalog(history)

    if not enriched_history:
        raise SystemExit("No watched movies could be enriched via TMDB.")
    if not enriched_candidates:
        raise SystemExit("TMDB did not return enough candidate movies for this history.")

    profile, recommendations = recommend(
        history=history,
        enriched_history=enriched_history,
        candidates=enriched_candidates,
        limit=args.limit,
    )

    print(render_text(profile, recommendations))
    if args.output:
        write_json(args.output, profile, recommendations)
        print(f"\nSaved JSON results to {args.output}")


def _inspect_export(args: argparse.Namespace) -> None:
    history = load_letterboxd_export(args.export_zip)
    rated = [movie for movie in history if movie.rating is not None]
    liked = [movie for movie in history if movie.liked]
    print(f"Movies watched: {len(history)}")
    print(f"Movies with ratings: {len(rated)}")
    print(f"Liked movies: {len(liked)}")
    print("Recent sample:")
    for movie in history[: min(8, len(history))]:
        year = f" ({movie.year})" if movie.year else ""
        rating = f" - {movie.rating:g}/5" if movie.rating is not None else ""
        print(f"- {movie.title}{year}{rating}")


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="movie-match",
        description="Explainable AI movie recommendations from Letterboxd and TMDB metadata.",
    )
    subcommands = parser.add_subparsers(dest="command")

    recommend_parser = subcommands.add_parser("recommend", help="Rank compatible movies.")
    recommend_parser.add_argument("export_zip", help="Path to the Letterboxd export .zip file.")
    recommend_parser.add_argument(
        "--candidates",
        default=None,
        help=f"Optional CSV with candidate titles to enrich and rank. Defaults to TMDB recommendations. Example: {DEFAULT_CANDIDATES}",
    )
    recommend_parser.add_argument("--limit", type=int, default=10, help="Number of movies to return.")
    recommend_parser.add_argument("--output", help="Optional JSON output path.")
    recommend_parser.add_argument("--read-access-token", help="TMDB read access token. Defaults to TMDB_READ_ACCESS_TOKEN.")
    recommend_parser.add_argument("--api-key", help="TMDB API key fallback. Defaults to TMDB_API_KEY.")

    inspect_parser = subcommands.add_parser("inspect-export", help="Validate and summarize a Letterboxd export.")
    inspect_parser.add_argument("export_zip", help="Path to the Letterboxd export .zip file.")

    return parser
