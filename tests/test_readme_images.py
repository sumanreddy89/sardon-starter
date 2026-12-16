"""Every README screenshot exists, has alt text and says its data is invented; the set stays small."""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
README = (ROOT / "README.md").read_text()
IMAGES = sorted((ROOT / "docs" / "images").glob("*.png"))


class ReadmeImages(unittest.TestCase):
    def test_each_image_is_used_once_with_alt_text_and_the_invented_line(self):
        used = re.findall(r"!\[([^\]]*)\]\((docs/images/[^)]+)\)\n\n(\*[^*]+\*[^\n]*(?:\n\n[^\n!#>][^\n]*)?)", README)
        self.assertEqual(sorted(p for _, p, _ in used), [f"docs/images/{p.name}" for p in IMAGES])
        for alt, path, after in used:
            self.assertGreater(len(alt), 20, path)
            self.assertIn("invented data", after.lower(), path)

    def test_says_the_screenshots_are_the_full_build(self):
        line = "Screenshots are from the full build's [public demo]"
        self.assertEqual(README.count(line), 2)
        self.assertIn("The kit sets up three agents and the check, and you read results in your Notion hub.", README)

    def test_total_under_one_megabyte(self):
        self.assertLess(sum(p.stat().st_size for p in IMAGES), 1_000_000)


if __name__ == "__main__":
    unittest.main()
