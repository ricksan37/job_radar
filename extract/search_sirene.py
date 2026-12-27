"""Search every employer in SIRENE, the official register of French companies.

Asks the API Recherche d'entreprises for the name of each employer seen in the
alert emails or in the latest France Travail pull. Candidates are written as
they come: choosing the right one is dbt's job, so that the rule stays testable.

Names already searched are skipped, so a stopped run resumes and the next ones
only ask for new employers. Delete the output file to search everything again.

Run from the repository root, after parse_emails.py:
    python3 extract/search_sirene.py data ../france_data_market/data/raw
"""

import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

API = "https://recherche-entreprises.api.gouv.fr/search"
# The API allows 7 calls per second.
PAUSE_SECONDS = 0.2
RETRY_WAITS = (2, 10, 30)
# The API refuses shorter names.
SHORTEST_NAME = 3
# Large groups have many legal units with close names.
CANDIDATES = 10
# Sole traders are registered under their own name: they are left out so that
# no private person ends up in the file. Company officers are not kept either.
SOLE_TRADER = "1000"
FIELDS = (
    "siren", "nom_complet", "nom_raison_sociale", "sigle", "nature_juridique", "etat_administratif",
    "date_creation", "tranche_effectif_salarie", "annee_tranche_effectif_salarie", "categorie_entreprise",
    "nombre_etablissements_ouverts",
)


def employer_names(emails_file: Path, pulls_folder: Path) -> list[str]:
    """Return each employer name once, ignoring case, in alphabetical order."""
    names = [json.loads(line)["company"] for line in emails_file.read_text(encoding="utf-8").splitlines()]
    # File names end with the date and time of the pull: the last one is the latest.
    latest_pull = max(pulls_folder.glob("job_offers_*.json"))
    for offer in json.loads(latest_pull.read_text(encoding="utf-8"))["resultats"]:
        names.append(offer.get("entreprise", {}).get("nom"))
    unique = {name.strip().casefold(): name.strip() for name in names if name and name.strip()}
    return [unique[key] for key in sorted(unique)]


def trim(candidate: dict) -> dict:
    """Keep the useful fields of a candidate, and where its head office is."""
    head_office = candidate.get("siege") or {}
    return {**{field: candidate.get(field) for field in FIELDS}, "departement": head_office.get("departement")}


def search(name: str) -> list[dict]:
    """Return the candidates for one name, best match first.

    Raises the last error when the API still fails after every retry.
    """
    if len(name) < SHORTEST_NAME:
        return []
    url = f"{API}?{urllib.parse.urlencode({'q': name, 'per_page': CANDIDATES})}"
    request = urllib.request.Request(url, headers={"User-Agent": "job_radar"})
    for wait in (*RETRY_WAITS, None):
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                results = json.load(response)["results"]
            return [trim(found) for found in results if found.get("nature_juridique") != SOLE_TRADER]
        except urllib.error.URLError as error:
            # HTTPError is a URLError: a refused request (4xx) would fail again.
            refused = isinstance(error, urllib.error.HTTPError) and error.code < 500 and error.code != 429
            if refused or wait is None:
                print(f"Stopped at {name!r}: {error}")
                raise
            time.sleep(wait)


def main() -> int:
    """Search the new employers and add them to the output file."""
    if len(sys.argv) != 3:
        print(__doc__)
        return 1
    folder, pulls_folder = Path(sys.argv[1]), Path(sys.argv[2])
    names = employer_names(folder / "parsed" / "email_offers.jsonl", pulls_folder)

    target = folder / "raw" / "sirene_search.jsonl"
    done = set()
    if target.exists():
        done = {json.loads(line)["company_name"].casefold() for line in target.read_text("utf-8").splitlines()}
    new_names = [name for name in names if name.casefold() not in done]
    print(f"{len(names)} employers, {len(new_names)} to search")

    found = 0
    with target.open("a", encoding="utf-8") as handle:
        for position, name in enumerate(new_names, 1):
            candidates = search(name)
            found += bool(candidates)
            handle.write(json.dumps({"company_name": name, "candidates": candidates}, ensure_ascii=False) + "\n")
            handle.flush()
            if position % 50 == 0:
                print(f"  {position}/{len(new_names)}", flush=True)
            time.sleep(PAUSE_SECONDS)
    print(f"{found} of {len(new_names)} have at least one candidate, written to {target}")
    return 0


if __name__ == "__main__":
    sys.exit(main())