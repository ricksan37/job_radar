"""Check on made-up emails that nothing private is written.

Run from the repository root: make test
"""

import base64
import sys
import unittest
from email.message import EmailMessage
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "extract"))

from fetch_emails import clean, html_to_text, offer_link, to_record  # noqa: E402
from parse_emails import parse_email  # noqa: E402

HELLOWORK_OFFER = "https://www.hellowork.com/fr-fr/emplois/12345.html"


def hellowork_tracking(address: str) -> str:
    """Return a tracking link built like the ones of Hellowork."""
    encoded = base64.urlsafe_b64encode(f"x|{address}|made-up".encode()).decode().rstrip("=")
    return f"https://emails.hellowork.com/clic/abc/{encoded}"


def message(sender: str, body: str, subtype: str) -> dict:
    """Return a made-up message as the Gmail API gives it."""
    email = EmailMessage()
    email["From"], email["To"], email["Subject"] = sender, "someone@example.com", "Une offre"
    email.set_content(body, subtype=subtype)
    raw = base64.urlsafe_b64encode(email.as_bytes()).decode().rstrip("=")
    return {"id": "made-up", "internalDate": "1796110500000", "raw": raw}


class Links(unittest.TestCase):
    def test_an_offer_keeps_its_public_address_only(self):
        self.assertEqual(
            offer_link("https://www.linkedin.com/comm/jobs/view/42/?midToken=secret&trackingId=x"),
            "https://www.linkedin.com/jobs/view/42/")
        self.assertEqual(
            offer_link("https://fr.indeed.com/rc/clk/dl?jk=a1b2&tmtk=secret"), "https://fr.indeed.com/viewjob?jk=a1b2")
        self.assertEqual(offer_link(hellowork_tracking(HELLOWORK_OFFER)), HELLOWORK_OFFER)

    def test_any_other_link_is_removed(self):
        for link in ("https://www.linkedin.com/comm/settings?otpToken=secret",
                     "https://fr.indeed.com/pagead/clk/dl?ad=secret",
                     hellowork_tracking("https://www.hellowork.com/fr-fr/compte?token=secret")):
            self.assertEqual(clean(f"Lien : {link}"), "Lien : [link removed]")


class Recipient(unittest.TestCase):
    def test_name_and_address_are_removed(self):
        text = clean("Offre\nCet e-mail est destiné à Prénom Nom (Métier)\nÉcrit à prenom.nom@example.com")
        self.assertNotIn("Nom", text)
        self.assertNotIn("example.com", text)


class Messages(unittest.TestCase):
    def test_html_email_can_be_read_as_offers(self):
        link = hellowork_tracking(HELLOWORK_OFFER)
        body = f"""<style>td {{ color: red }}</style><table>
            <tr><td>1 nouvelle offre</td></tr>
            <tr><td><a href="{link}"> Data Analyst H/F </a></td></tr>
            <tr><td>Atelier Girouette</td><td>Super recruteur</td></tr>
            <tr><td><a href=#>Lyon - 69</a></td><td><a href=#>CDI</a></td></tr>
            <tr><td><!--[if mso]> Voir <![endif]--><a href="{link}">Voir l’offre</a></td></tr></table>"""
        record = to_record(message("Hellowork <notification@emails.hellowork.com>", body, "html"))
        self.assertNotIn("color", record["body"])
        [offer] = parse_email(record)
        self.assertEqual(
            (offer["title"], offer["company"], offer["location"], offer["contract"], offer["url"]),
            ("Data Analyst H/F", "Atelier Girouette", "Lyon - 69", "CDI", HELLOWORK_OFFER))
        self.assertEqual(record["received_at"], "2026-12-01T07:35:00Z")

    def test_a_sender_that_only_looks_like_a_job_board_is_ignored(self):
        self.assertIsNone(to_record(message("x-notification@emails.hellowork.com", "Bonjour", "plain")))


if __name__ == "__main__":
    unittest.main()
