# AI method

This prototype is a content-based recommender. It does not ask a generative AI model
to invent taste labels. Instead, it turns the user's Letterboxd history and movie
metadata into comparable feature vectors.

## Input signals

- Letterboxd ratings, likes, rewatch flags and diary tags
- Movie genres
- Directors, writers and main actors
- Plot keywords
- TMDB audience rating and vote count as a small quality prior

## User profile

Each watched movie receives an affinity value. A 5-star liked rewatch matters more
than an unrated casual watch. The system then accumulates weighted genre, people and
keyword signals.

## Candidate generation

The highest-affinity watched films become TMDB seeds. The prototype resolves each
seed with TMDB search, requests related movies from TMDB recommendations, removes
films already present in the Letterboxd export, deduplicates by TMDB id and then
enriches the remaining candidates with credits, genres, keywords and overview.

## Candidate scoring

Each candidate receives four component scores:

| Component | Weight |
| --- | ---: |
| Genre cosine similarity | 42% |
| Creative people cosine similarity | 18% |
| Plot keyword cosine similarity | 24% |
| TMDB quality prior | 16% |

The final score is rounded to a 0-100 compatibility value. Recommendations include
human-readable reasons based on the strongest overlapping signals.

## Why this counts as AI

The project uses a classic AI recommender technique: representing items and users as
features, then ranking options by similarity and weighted evidence. The model is
simple enough to audit, but still adaptive because each user's export changes the
profile and the ranking.
