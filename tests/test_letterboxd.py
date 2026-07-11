from __future__ import annotations

import zipfile
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from letterboxd_tmdb_ai.letterboxd import load_letterboxd_export


class LetterboxdExportTests(TestCase):
    def test_load_letterboxd_export_merges_rating_likes_and_diary(self):
        with TemporaryDirectory() as directory:
            export_path = self._make_export(Path(directory))

            movies = load_letterboxd_export(export_path)

            self.assertEqual(len(movies), 1)
            self.assertEqual(movies[0].title, "Her")
            self.assertEqual(movies[0].year, 2013)
            self.assertEqual(movies[0].rating, 5)
            self.assertEqual(movies[0].watched_date, "2024-01-03")
            self.assertTrue(movies[0].liked)
            self.assertTrue(movies[0].rewatch)
            self.assertEqual(movies[0].tags, ("lonely", "tender"))

    def _make_export(self, directory: Path) -> Path:
        export_path = directory / "letterboxd.zip"
        with zipfile.ZipFile(export_path, "w") as archive:
            archive.writestr(
                "watched.csv",
                "Date,Name,Year,Letterboxd URI\n2024-01-02,Her,2013,https://boxd.it/1\n",
            )
            archive.writestr(
                "ratings.csv",
                "Date,Name,Year,Letterboxd URI,Rating\n2024-01-02,Her,2013,https://boxd.it/1,4.5\n",
            )
            archive.writestr(
                "diary.csv",
                "Date,Name,Year,Letterboxd URI,Rating,Rewatch,Tags,Watched Date\n"
                "2024-01-03,Her,2013,https://boxd.it/1,5,Yes,\"lonely, tender\",2024-01-03\n",
            )
            archive.writestr(
                "likes/films.csv",
                "Date,Name,Year,Letterboxd URI\n2024-01-03,Her,2013,https://boxd.it/1\n",
            )
        return export_path
