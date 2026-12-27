"""Collect the new job alert emails from Gmail.

Replaces copying them by hand. Access is read-only: the scope below lets nobody
send, change or delete an email. Only the alerts of the three job boards are
read, and the email address, sign-in links and tracking links are removed before
anything is written.

The key given by Google stays out of the repository, in ~/.config/job_radar,
readable by its owner only.

Run from the repository root:
    # Once: opens the browser to give access, with the client file from Google.
    .venv/bin/python extract/fetch_emails.py connect ~/Downloads/client_secret*.json
    # Then, as often as needed: only new emails are written.
    .venv/bin/python extract/fetch_emails.py data
"""

import base64
import json
import re
import shutil
import sys
from datetime import datetime, timezone
from email import message_from_bytes, policy
from email.message import EmailMessage
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from google.auth.exceptions import RefreshError
from google.auth.transport.requests import AuthorizedSession
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow

SCOPES = ["https://www.googleapis.com/auth/gmail.readonly"]
API = "https://gmail.googleapis.com/gmail/v1/users/me/messages"
CONFIG = Path.home() / ".config" / "job_radar"
CLIENT_FILE = CONFIG / "client.json"
TOKEN_FILE = CONFIG / "token.json"

SENDERS = {
    "jobalerts-noreply@linkedin.com": "linkedin",
    "donotreply@jobalert.indeed.com": "indeed",
    "notification@emails.hellowork.com": "hellowork",
}
# Wide enough to catch up after a holiday: emails already collected are skipped.
WINDOW_DAYS = 30

LINK = re.compile(r"https?://[^\s)\]>\"]+")
HELLOWORK_OFFER = re.compile(r"https://www\.hellowork\.com/fr-fr/emplois/\d+\.html")
# LinkedIn ends its emails with the name and the headline of the recipient.
RECIPIENT_LINE = re.compile(r"^Cet e-mail est destiné à .*$", re.MULTILINE)
# Invisible character that LinkedIn repeats to pad the preview of an email.
PADDING = "\u034f"


class CellReader(HTMLParser):
    """Turn an email made of tables into text, one line per cell.

    Links are written [text](address), the layout that parse_emails.py reads.
    """

    def __init__(self) -> None:
        super().__init__()
        self.parts: list[str] = []
        self.address = ""
        self.hidden = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in ("style", "script", "title"):
            self.hidden += 1
        elif tag in ("td", "br"):
            self.parts.append("\n")
        elif tag == "a":
            self.address = dict(attrs).get("href") or ""
            self.parts.append("[")

    def handle_endtag(self, tag: str) -> None:
        if tag in ("style", "script", "title"):
            self.hidden -= 1
        elif tag == "td":
            self.parts.append("\n")
        elif tag == "a":
            self.parts.append(f"]({self.address})")

    def handle_data(self, data: str) -> None:
        if not self.hidden:
            self.parts.append(re.sub(r"\s+", " ", data))


def html_to_text(html: str) -> str:
    """Return the cells of an email that are not empty, one per line."""
    reader = CellReader()
    reader.feed(html)
    reader.close()
    lines = (line.strip() for line in "".join(reader.parts).splitlines())
    return "\n".join(line for line in lines if line)


def offer_link(link: str) -> str | None:
    """Return the public address of the offer behind a tracking link, or None."""
    parts = urlsplit(link)
    if parts.netloc.endswith("linkedin.com"):
        found = re.search(r"/jobs/view/(\d+)", parts.path)
        return f"https://www.linkedin.com/jobs/view/{found[1]}/" if found else None
    if parts.netloc.endswith("indeed.com"):
        key = parse_qs(parts.query).get("jk")
        return f"https://fr.indeed.com/viewjob?jk={key[0]}" if key else None
    if parts.netloc == "emails.hellowork.com":
        # The last part of the path holds the address, in base64.
        encoded = parts.path.rsplit("/", 1)[-1]
        try:
            decoded = base64.urlsafe_b64decode(encoded + "=" * (-len(encoded) % 4)).decode("utf-8", "ignore")
        except ValueError:
            return None
        found = HELLOWORK_OFFER.search(decoded)
        return found[0] if found else None
    return None


def clean(text: str) -> str:
    """Remove what identifies the recipient, and every link that is not an offer."""
    text = LINK.sub(lambda link: offer_link(link[0]) or "[link removed]", text)
    text = re.sub(r"[\w.+-]+@[\w-]+\.[\w.-]+", "[address removed]", RECIPIENT_LINE.sub("", text))
    return text.replace(PADDING, "").replace("\r\n", "\n")


def to_record(message: dict) -> dict | None:
    """Turn a message of the Gmail API into a line of the raw file.

    Returns None when the sender is not exactly one of the job boards: the
    search of Gmail also accepts addresses that only look like them.
    """
    raw = message["raw"]
    email: EmailMessage = message_from_bytes(
        base64.urlsafe_b64decode(raw + "=" * (-len(raw) % 4)), policy=policy.default)
    sender = email["from"].addresses[0].addr_spec.lower()
    if sender not in SENDERS:
        return None
    body = email.get_body(("plain", "html"))
    content = body.get_content()
    received = datetime.fromtimestamp(int(message["internalDate"]) / 1000, timezone.utc)
    return {
        "message_id": message["id"],
        "job_board": SENDERS[sender],
        "received_at": received.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "subject": clean(str(email["subject"])),
        "body": clean(html_to_text(content) if body.get_content_subtype() == "html" else content),
    }


def known_ids(raw_folder: Path) -> set[str]:
    """Return the ids of the emails already collected."""
    return {json.loads(line)["message_id"]
            for path in raw_folder.glob("alert_emails_*.jsonl")
            for line in path.read_text(encoding="utf-8").splitlines()}


def list_ids(session: AuthorizedSession) -> list[str]:
    """Return the ids of the alerts received in the window."""
    query = f"{{{' '.join(f'from:{sender}' for sender in SENDERS)}}} newer_than:{WINDOW_DAYS}d"
    ids, params = [], {"q": query, "maxResults": 100}
    while True:
        response = session.get(API, params=params, timeout=30)
        response.raise_for_status()
        page = response.json()
        ids += [message["id"] for message in page.get("messages", [])]
        if "nextPageToken" not in page:
            return ids
        params["pageToken"] = page["nextPageToken"]


def save_token(credentials: Credentials) -> None:
    """Keep the key of the mailbox, readable by its owner only."""
    TOKEN_FILE.touch(mode=0o600)
    TOKEN_FILE.write_text(credentials.to_json(), encoding="utf-8")


def connect(client_file: Path) -> None:
    """Ask for access in the browser and keep the key."""
    CONFIG.mkdir(parents=True, exist_ok=True, mode=0o700)
    if client_file != CLIENT_FILE:
        shutil.move(client_file, CLIENT_FILE)
        CLIENT_FILE.chmod(0o600)
    flow = InstalledAppFlow.from_client_secrets_file(str(CLIENT_FILE), SCOPES)
    save_token(flow.run_local_server(port=0))
    print(f"Access given, key kept in {CONFIG}")


def collect(folder: Path) -> int:
    """Write the new emails to one file and return their number."""
    session = AuthorizedSession(Credentials.from_authorized_user_file(str(TOKEN_FILE), SCOPES))
    raw_folder = folder / "raw"
    known = known_ids(raw_folder)
    records = []
    for message_id in list_ids(session):
        if message_id in known:
            continue
        response = session.get(f"{API}/{message_id}", params={"format": "raw"}, timeout=30)
        response.raise_for_status()
        if record := to_record(response.json()):
            records.append(record)
    if records:
        records.sort(key=lambda record: record["received_at"])
        target = raw_folder / f"alert_emails_{datetime.now():%Y-%m-%d_%H%M%S}.jsonl"
        target.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in records), encoding="utf-8")
        print(f"{len(records)} new emails written to {target}")
    else:
        print("No new email")
    return len(records)


def main() -> int:
    """Give access, or collect the new emails of a folder."""
    if len(sys.argv) == 3 and sys.argv[1] == "connect":
        connect(Path(sys.argv[2]))
        return 0
    if len(sys.argv) != 2 or sys.argv[1] == "connect":
        print(__doc__)
        return 1
    if not TOKEN_FILE.exists():
        print("No access to Gmail yet: run the connect command first.")
        return 1
    try:
        collect(Path(sys.argv[1]))
    except RefreshError as error:
        print(f"Google no longer accepts the key, run the connect command again with {CLIENT_FILE}: {error}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
