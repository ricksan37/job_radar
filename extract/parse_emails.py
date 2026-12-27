"""Turn job alert emails into one line per offer shown in an email.

Each job board writes its emails in its own layout, so each has its own reader.
Values are kept as written: cleaning, qualifying and deduplicating are dbt's
job, so that every rule stays testable.

The run fails when an email holds more offers than were read. A layout change
would otherwise look like a quiet week.

Run from the repository root:
    python3 extract/parse_emails.py              # data/, private
    python3 extract/parse_emails.py examples     # made-up emails
"""

import html
import json
import re
import sys
from collections import Counter
from pathlib import Path

LINKEDIN_OFFER = re.compile(r"^Voir l’offre d’emploi\s*:\s*(\S+)")
LINKEDIN_SEPARATOR = re.compile(r"^-{20,}$")
LINKEDIN_SEARCH = re.compile(r"alerte Emploi pour (.+)$|votre alerte pour “(.+?)”")

INDEED_LINK = re.compile(r"^(https://fr\.indeed\.com/viewjob\?jk=\w+|\[link removed\])$")
INDEED_COUNT = re.compile(r"sur (\d+) nouveaux (?:postes|emplois)")
INDEED_SEARCH = re.compile(r"^\d+ nouveaux emplois (.+)$|^1 nouvel emploi (.+)$", re.MULTILINE)
INDEED_SALARY = re.compile(r"€.*\bpar (?:an|mois|semaine|jour|heure)\b")
INDEED_POSTED = re.compile(r"^(?:il y a .+|Publié à l'instant)$")
INDEED_BADGES = {"Candidature simplifiée", "Employeur réactif"}

HELLOWORK_TITLE = re.compile(r"^\[\s*(.+?)\s*\]\((https://www\.hellowork\.com/fr-fr/emplois/\d+\.html)\)$")
HELLOWORK_FIELD = re.compile(r"^\[\s*(.+?)\s*\]\(#\)$")
HELLOWORK_COUNT = re.compile(r"(\d+) nouvelles? offres?")
# Below this sentence, Hellowork adds offers that the alert did not ask for.
HELLOWORK_SUGGESTIONS = "on a pensé à vous"


class LayoutError(Exception):
    """An email does not have the expected layout."""


def offer(title: str, company: str | None, location: str | None, **fields) -> dict:
    """Return an offer with every field present, None when the email is silent."""
    base = {"title": title, "company": company, "location": location, "contract": None, "salary": None,
            "posted": None, "excerpt": None, "url": None, "is_suggestion": False}
    return {**base, **fields}


def check_count(expected: int, found: int) -> None:
    """Raise LayoutError when offers are missing or in excess."""
    if expected != found:
        raise LayoutError(f"{expected} offers expected, {found} read")


def read_linkedin(body: str) -> tuple[str | None, list[dict]]:
    """Return the search of the alert and its offers.

    LinkedIn announces more offers than it lists, so the check counts the links
    of the email, not the number in its subject.
    """
    search, offers, block = None, [], []
    for line in (raw.strip() for raw in body.splitlines()):
        found = LINKEDIN_SEARCH.search(line)
        if found:
            search = found[1] or found[2]
            block = []
        elif LINKEDIN_SEPARATOR.match(line):
            block = []
        elif link := LINKEDIN_OFFER.match(line):
            if len(block) < 3:
                raise LayoutError(f"title, company and city expected, got {block}")
            offers.append(offer(*block[:3], url=link[1]))
            block = []
        elif line:
            block.append(line)
    check_count(len(re.findall(r"linkedin\.com/jobs/view/", body)), len(offers))
    return search, offers


def read_indeed(body: str) -> tuple[str | None, list[dict]]:
    """Return the search of the alert and its offers.

    Sponsored offers have no stable address: their link was removed with the
    tracking data, so their url is None.
    """
    found = INDEED_SEARCH.search(body)
    search = (found[1] or found[2]) if found else None
    # The first link leads to the results page, not to an offer.
    _, _, listing = body.partition("Voir les résultats correspondants sur Indeed")
    listing = listing.partition("\n")[2].partition("Ne partagez pas cet email")[0]

    offers, block = [], []
    for line in (raw.strip() for raw in listing.splitlines()):
        if not INDEED_LINK.match(line):
            if line:
                block.append(line)
            continue
        if len(block) < 2:
            raise LayoutError(f"title and company expected, got {block}")
        # A company name can hold " - ", a city in this layout does not.
        company, _, location = block[1].rpartition(" - ")
        details = block[2:]
        excerpt = [d for d in details if not INDEED_SALARY.search(d) and not INDEED_POSTED.match(d)
                   and d not in INDEED_BADGES]
        offers.append(offer(
            html.unescape(block[0]),
            html.unescape(company or location),
            location if company else None,
            salary=next((d for d in details if INDEED_SALARY.search(d)), None),
            posted=next((d for d in details if INDEED_POSTED.match(d)), None),
            excerpt=re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html.unescape(" ".join(excerpt)))).strip() or None,
            url=line if line.startswith("https") else None,
        ))
        block = []
    count = INDEED_COUNT.search(body)
    if not count:
        raise LayoutError("number of offers not found")
    check_count(int(count[1]), len(offers))
    return search, offers


def read_hellowork(body: str) -> tuple[None, list[dict]]:
    """Return the offers of the alert, then the suggestions Hellowork adds.

    The email never states the search.
    """
    offers, current, is_suggestion = [], None, False
    for raw in body.splitlines():
        cell = raw.strip().strip("|").strip()
        if HELLOWORK_SUGGESTIONS in cell:
            is_suggestion = True
        elif title := HELLOWORK_TITLE.match(cell):
            if title[1].startswith("Voir l’offre"):
                current = None
            else:
                current = offer(title[1], None, None, url=title[2], is_suggestion=is_suggestion)
                offers.append(current)
        elif current and cell:
            field = HELLOWORK_FIELD.match(cell)
            if not field:
                # The name can be followed by a badge, as in "Name | | Super recruteur".
                current["company"] = current["company"] or cell.split("|")[0].strip()
            elif "€" in field[1]:
                current["salary"] = field[1]
            elif current["location"] is None:
                current["location"] = field[1]
            else:
                current["contract"] = field[1]
    count = HELLOWORK_COUNT.search(body)
    if not count:
        raise LayoutError("number of offers not found")
    check_count(int(count[1]), sum(not o["is_suggestion"] for o in offers))
    if incomplete := [o["title"] for o in offers if not o["company"] or not o["location"]]:
        raise LayoutError(f"company or city missing for {incomplete}")
    return None, offers


READERS = {"linkedin": read_linkedin, "indeed": read_indeed, "hellowork": read_hellowork}


def parse_email(email: dict) -> list[dict]:
    """Return the offers of one email, each with the email it comes from."""
    search, offers = READERS[email["job_board"]](email["body"])
    origin = {key: email[key] for key in ("message_id", "job_board", "received_at")}
    return [{**origin, "position": position, "search": search, **item} for position, item in enumerate(offers, 1)]


def main() -> int:
    """Read every email file of a folder, write the offers and print a summary."""
    folder = Path(sys.argv[1] if len(sys.argv) > 1 else "data")
    # The same email can sit in two collections: the last one wins.
    emails = {}
    for path in sorted((folder / "raw").glob("alert_emails_*.jsonl")):
        for line in path.read_text(encoding="utf-8").splitlines():
            email = json.loads(line)
            emails[email["message_id"]] = email
    if not emails:
        print(f"No email found in {folder / 'raw'}")
        return 1

    offers, errors = [], []
    for email in sorted(emails.values(), key=lambda e: e["received_at"]):
        try:
            offers.extend(parse_email(email))
        except LayoutError as error:
            errors.append(f"{email['received_at'][:10]} {email['job_board']} {email['message_id']}: {error}")

    print(f"{len(emails)} emails, {len(offers)} offers read")
    for board, count in Counter(o["job_board"] for o in offers).most_common():
        print(f"  {count:>4}  {board}")
    if errors:
        print("Nothing written, layout not recognised:", *errors, sep="\n  ")
        return 1

    target = folder / "parsed" / "email_offers.jsonl"
    target.parent.mkdir(exist_ok=True)
    target.write_text("".join(json.dumps(o, ensure_ascii=False) + "\n" for o in offers), encoding="utf-8")
    print(f"Written to {target}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
