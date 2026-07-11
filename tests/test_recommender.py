from __future__ import annotations

from unittest import TestCase

from letterboxd_tmdb_ai.models import MovieMetadata, WatchedMovie
from letterboxd_tmdb_ai.recommender import build_taste_profile, recommend


class RecommenderTests(TestCase):
    def test_recommendation_ranks_compatible_movie_first(self):
        history = [
            WatchedMovie(title="Her", year=2013, rating=5, liked=True, tags=("lonely", "technology")),
            WatchedMovie(title="Arrival", year=2016, rating=4.5, liked=True, tags=("language",)),
        ]
        enriched_history = {
            history[0]: MovieMetadata(
                tmdb_id=152601,
                title="Her",
                year=2013,
                genres=("Drama", "Romance", "Sci-Fi"),
                directors=("Spike Jonze",),
                actors=("Joaquin Phoenix", "Scarlett Johansson"),
                plot="A lonely writer develops an unlikely relationship with an operating system.",
                tmdb_rating=8.0,
                tmdb_votes=700000,
            ),
            history[1]: MovieMetadata(
                tmdb_id=329865,
                title="Arrival",
                year=2016,
                genres=("Drama", "Sci-Fi"),
                directors=("Denis Villeneuve",),
                actors=("Amy Adams", "Jeremy Renner"),
                plot="A linguist works with the military to communicate with alien lifeforms.",
                tmdb_rating=7.9,
                tmdb_votes=800000,
            ),
        }
        candidates = [
            MovieMetadata(
                tmdb_id=264660,
                title="Ex Machina",
                year=2014,
                genres=("Drama", "Sci-Fi", "Thriller"),
                directors=("Alex Garland",),
                actors=("Alicia Vikander", "Domhnall Gleeson"),
                plot="A programmer evaluates a mysterious artificial intelligence in a remote home.",
                tmdb_rating=7.7,
                tmdb_votes=650000,
            ),
            MovieMetadata(
                tmdb_id=680,
                title="Pulp Fiction",
                year=1994,
                genres=("Crime", "Drama"),
                directors=("Quentin Tarantino",),
                actors=("John Travolta", "Samuel L. Jackson"),
                plot="Interwoven crime stories unfold in Los Angeles.",
                tmdb_rating=8.9,
                tmdb_votes=2200000,
            ),
        ]

        profile, recommendations = recommend(history, enriched_history, candidates, limit=2)

        self.assertGreater(profile.confidence, 0.5)
        self.assertEqual(recommendations[0].title, "Ex Machina")
        self.assertGreater(recommendations[0].score, recommendations[1].score)
        self.assertTrue(recommendations[0].reasons)

    def test_build_profile_exposes_weighted_signals(self):
        watched = WatchedMovie(title="Moonlight", year=2016, rating=5, liked=True)
        metadata = MovieMetadata(
            tmdb_id=376867,
            title="Moonlight",
            year=2016,
            genres=("Drama",),
            directors=("Barry Jenkins",),
            actors=("Mahershala Ali",),
            plot="A young man grows up while searching for identity, family and love.",
        )

        profile = build_taste_profile([watched], {watched: metadata})

        self.assertEqual(profile.top_genres[0][0], "Drama")
        self.assertIn("identity", {keyword for keyword, _ in profile.top_keywords})
