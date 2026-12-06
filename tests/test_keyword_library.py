from __future__ import annotations


import tempfile
import unittest
from pathlib import Path

from keyword_workflow.keyword_library import read_words


class KeywordLibraryTests(unittest.TestCase):
    def test_reads_and_deduplicates_words(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "words.txt"
            path.write_text(
                "starlink mount\nStarlink Mount\nwall  mount\n",
                encoding="utf-8",
            )
            self.assertEqual(
                read_words(path),
                ["starlink mount", "wall mount"],
            )

    def test_rejects_empty_file(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "words.txt"
            path.write_text("\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "为空"):
                read_words(path)


if __name__ == "__main__":
    unittest.main()
