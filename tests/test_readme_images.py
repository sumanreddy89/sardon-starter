"""Every README screenshot exists, has alt text and says its data is invented; the set stays small."""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
README = (ROOT / "README.md").read_text()
IMAGES = sorted((ROOT / "docs" / "images").glob("*.png"))


class ReadmeImages(unittest.TestCase):
    def test_each_image_is_used_once_with_alt_text_and_the_invented_line(self):
        used = re.findall(r"!\[([^\]]*)\]\((docs/images/[^)]+)\)\n\n\*[^*]+\* (Invented data)", README)
        self.assertEqual(sorted(p for _, p, _ in used), [f"docs/images/{p.name}" for p in IMAGES])
        for alt, path, _ in used:
            self.assertGreater(len(alt), 20, path)

    def test_total_under_one_megabyte(self):
        self.assertLess(sum(p.stat().st_size for p in IMAGES), 1_000_000)


if __name__ == "__main__":
    unittest.main()
