"""Check that no real offer can reach the public page.

Run from the repository root: make test
"""

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from build_page import count_real_offers, fill_template  # noqa: E402

RAW = ROOT / "examples" / "raw"
MADE_UP = {"offer_url": "https://www.linkedin.com/jobs/view/0000000001/", "job_title": "Analytics Engineer"}


class PublicPage(unittest.TestCase):
    def test_made_up_offers_are_accepted(self):
        without_link = {"offer_url": None, "job_title": "Analytics Engineer"}
        self.assertEqual(count_real_offers([MADE_UP, without_link], RAW), 0)

    def test_an_unknown_link_is_counted_even_with_a_known_title(self):
        real = {**MADE_UP, "offer_url": "https://www.linkedin.com/jobs/view/1234567890/"}
        self.assertEqual(count_real_offers([MADE_UP, real], RAW), 1)

    def test_a_title_cannot_close_the_script(self):
        page = fill_template("<script>__OFFERS__</script>", [{"job_title": "</script><b>"}])
        self.assertEqual(page.count("</script>"), 1)


if __name__ == "__main__":
    unittest.main()
