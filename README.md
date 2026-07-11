# Letterboxd TMDB AI

Building AI course project

## Summary

Letterboxd TMDB AI recommends compatible films from a personal Letterboxd export. It uses TMDB to identify watched films, collect related candidates, enrich metadata, and then ranks everything locally with an explainable AI recommender.

## Background

Choosing the next movie is surprisingly hard when a person has already watched many films. Generic popularity charts do not know whether someone prefers slow-burn mysteries, intimate dramas, animation, specific directors, or recurring themes.

This project solves three related problems:

* turning a Letterboxd history into usable personal data
* finding patterns in ratings, likes, genres, plots and creative people
* explaining why each recommended film is compatible instead of returning a mysterious list

My motivation is personal: I already track films on Letterboxd, but I want suggestions that reflect my actual taste and still leave room for discovery. The topic is interesting because it shows that AI can be useful without being opaque or invasive.

## How is it used?

The user exports their Letterboxd data as a `.zip` file, then runs the recommender locally:

```bash
uv sync
cp .env.example .env
# add TMDB_READ_ACCESS_TOKEN or TMDB_API_KEY to .env
uv run python -m letterboxd_tmdb_ai recommend path/to/letterboxd-export.zip --limit 10
```

The program reads the export, identifies the user's strongest watched films on TMDB, asks TMDB for related candidate films, enriches each candidate with metadata, creates a taste profile, ranks the candidates and prints a short explanation for every recommendation.

Example output:

```text
1. Ex Machina (2014) [tmdb:264660] - 82/100
   Director: Alex Garland
   Genres: Drama, Sci-Fi, Thriller
   - Genre affinity: Drama, Sci-Fi
   - Similar story signals: technology, identity
   - Strong TMDB audience rating: 7.7/10
```

The main users are film fans who already use Letterboxd. The people affected by the system are also filmmakers and platforms whose metadata is used, so the project must respect API terms, licenses and attribution.

## Data sources and AI methods

The project depends on:

| Source | Use |
| --- | --- |
| Letterboxd export zip | Personal watch history, ratings, likes, diary tags and rewatches |
| TMDB API | Movie matching, related candidates, genres, credits, keywords, overview, rating and vote count |
| Optional candidate CSV | Manual candidate titles for controlled experiments |

TMDB provides the movie catalog and candidate pool, but it does not decide the final order. The ranking is computed locally by the project.

The AI technique is a content-based recommender:

* each watched movie is weighted by rating, like, rewatch and tags
* genres, creative people, TMDB keywords and plot keywords become feature vectors
* candidates are compared with the user's profile using cosine similarity
* a small TMDB rating/vote prior helps avoid very weak candidates
* every score includes readable reasons

More detail is documented in [docs/AI_METHOD.md](docs/AI_METHOD.md).

## Challenges

This prototype does not solve every recommendation problem:

* TMDB recommendations are useful candidates, but still reflect the limits and popularity bias of the TMDB catalog
* metadata may be incomplete, ambiguous or biased toward better-known films
* search matching can choose the wrong film when titles are ambiguous
* taste is contextual: the best film for a quiet Sunday may not be the best film for a group night
* popularity signals can reinforce mainstream visibility
* the model cannot know whether a recommendation is emotionally appropriate for the user's current mood

Privacy is also important. The Letterboxd export can reveal personal habits, so the project is designed to run locally and does not upload the full history to a custom server.

## What next?

The project could grow in several directions:

* add a small web interface for uploading the Letterboxd zip
* cache and inspect TMDB matching decisions more explicitly
* learn different profiles for different moods, decades or viewing contexts
* add diversity controls so the list is compatible but not repetitive
* evaluate recommendation quality with feedback from real users
* compare explainable models against embeddings or hybrid recommenders

The next useful skills would be data engineering, recommender-system evaluation, API design and user research with film fans.

## Acknowledgments

* Final project structure inspired by the Building AI course by Reaktor and the University of Helsinki.
* Letterboxd export files are created by Letterboxd users from their own accounts.
* Movie metadata and candidate recommendations are requested from [TMDB](https://www.themoviedb.org/).
* This product uses the TMDB API but is not endorsed or certified by TMDB.
* This project is not endorsed by or affiliated with Letterboxd.

## Developer guide

Install and run with `uv`:

```bash
uv sync
uv run python -m unittest discover -s tests
uv run python -m letterboxd_tmdb_ai inspect-export path/to/letterboxd-export.zip
uv run python -m letterboxd_tmdb_ai recommend path/to/letterboxd-export.zip --output recommendations.json
```

By default the CLI uses TMDB's recommendation endpoint from the user's strongest watched films. You can also pass a custom candidate CSV:

```bash
uv run python -m letterboxd_tmdb_ai recommend export.zip --candidates data/starter_candidates.csv
```

The CSV format is:

```csv
title,year,seed
Aftersun,2022,intimate memory drama
Arrival,2016,cerebral science fiction
```
