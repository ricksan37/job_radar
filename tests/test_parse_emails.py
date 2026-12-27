"""Check the email reader on the made-up emails of examples/.

Run from the repository root: python3 -m unittest discover tests
"""

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "extract"))

from parse_emails import LayoutError, parse_email  # noqa: E402

EMAILS = {
    email["message_id"]: email
    for email in map(json.loads, (ROOT / "examples/raw/alert_emails_example.jsonl").read_text("utf-8").splitlines())
}


def offers_of(message_id: str) -> list[dict]:
    """Return the offers read in one example email."""
    return parse_email(EMAILS[message_id])


class LinkedIn(unittest.TestCase):
    def test_title_company_and_city_are_not_mixed_up(self):
        first = offers_of("example-linkedin-1")[0]
        self.assertEqual(
            (first["title"], first["company"], first["location"]), ("Analytics Engineer", "Nuage Pastel", "Rennes")
        )

    def test_search_is_read_in_both_layouts(self):
        self.assertEqual(offers_of("example-linkedin-1")[0]["search"], "analytics engineer (France)")
        self.assertEqual(offers_of("example-linkedin-2")[0]["search"], "Analytics Engineer, Data Analyst,…")

    def test_greeting_is_not_read_as_an_offer(self):
        self.assertEqual([o["title"] for o in offers_of("example-linkedin-2")], ["Data Analyst"])


class Indeed(unittest.TestCase):
    def test_company_name_keeps_its_own_dash(self):
        second = offers_of("example-indeed-1")[1]
        self.assertEqual((second["company"], second["location"]), ("Nuage Pastel - Studio", "Rennes (35)"))

    def test_sponsored_offer_is_kept_without_link(self):
        third = offers_of("example-indeed-1")[2]
        self.assertEqual((third["title"], third["url"]), ("Responsable d'entrepôt", None))

    def test_excerpt_holds_neither_badge_nor_html(self):
        self.assertEqual(offers_of("example-indeed-1")[2]["excerpt"], "Vous suivez les données de stock.")

    def test_missing_salary_stays_unknown(self):
        self.assertIsNone(offers_of("example-indeed-1")[1]["salary"])


class Hellowork(unittest.TestCase):
    def test_suggestions_are_told_apart(self):
        self.assertEqual([o["is_suggestion"] for o in offers_of("example-hellowork-1")], [False, True])

    def test_badge_is_not_part_of_the_company(self):
        self.assertEqual(offers_of("example-hellowork-1")[1]["company"], "Mutuelle du Vieux Moulin")

    def test_contract_and_salary(self):
        first = offers_of("example-hellowork-1")[0]
        self.assertEqual((first["contract"], first["salary"]), ("CDI", "38 000 - 44 000 € / an"))


class LostOffers(unittest.TestCase):
    """A layout change must stop the run, not shrink the result."""

    def broken(self, message_id: str, old: str, new: str) -> dict:
        email = EMAILS[message_id]
        self.assertIn(old, email["body"])
        return {**email, "body": email["body"].replace(old, new, 1)}

    def test_linkedin(self):
        with self.assertRaises(LayoutError):
            parse_email(self.broken("example-linkedin-1", "Voir l’offre d’emploi", "Découvrir l’offre"))

    def test_indeed(self):
        with self.assertRaises(LayoutError):
            parse_email(self.broken("example-indeed-1", "https://fr.indeed.com/viewjob", "https://fr.indeed.com/job"))

    def test_hellowork(self):
        with self.assertRaises(LayoutError):
            parse_email(self.broken("example-hellowork-1", "[ Data Analyst H/F ]", "Data Analyst H/F "))


if __name__ == "__main__":
    unittest.main()
