"""Build the offers page: one HTML file that opens without a server.

A page opened from disk cannot query DuckDB. This script reads the marts and
writes their rows into a copy of web/page_template.html.

There are two pages, one per folder of offers: data/page.html holds the real
ones and Git ignores it, docs/demo.html holds the made-up ones and GitHub Pages
publishes it. Both come from the same warehouse, so the public page is refused
as soon as one offer is not found in examples/raw/.

Run from the repository root, at the end of `make build` and `make demo`:
    .venv/bin/python scripts/build_page.py data
    .venv/bin/python scripts/build_page.py examples
"""

import base64
import json
import sys
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parent.parent
WAREHOUSE = ROOT / "warehouse.duckdb"
WEB = ROOT / "web"
PUBLIC_FOLDER = "examples"
PAGES = {
    "data": ROOT / "data" / "page.html",
    PUBLIC_FOLDER: ROOT / "docs" / "demo.html",
}
PUBLIC_NOTICE = "Version de démonstration : les entreprises et les offres sont inventées."

# The title breaks ties, so that two runs on the same data write the same page.
OFFERS = """
with offer_tools as (

    select
        offer_id,
        list_sort(list(tool)) as tools
    from bridge_offer_tools
    group by 1

)

select
    offers.job_title,
    offers.offer_url,
    offers.company_name,
    companies.company_category,
    companies.founded_year,
    cast(companies.last_funded_on as varchar) as last_funded_on,
    offers.location,
    locations.city_name,
    locations.department_code,
    locations.department_name,
    locations.region_name,
    offers.contract_type,
    offers.salary_text,
    offers.is_senior_role,
    offers.is_senior_role or offers.experience_years is not null
        as is_seniority_known,
    offers.is_data_job,
    offers.has_full_text,
    coalesce(offer_tools.tools, []) as tools,
    cast(offers.last_listed_on as varchar) as last_listed_on
from fct_offers as offers
left join dim_companies as companies
    on offers.company_key = companies.company_key
left join dim_locations as locations
    on offers.location_key = locations.location_key
left join offer_tools
    on offers.offer_id = offer_tools.offer_id
order by offers.last_listed_on desc, offers.job_title, offers.offer_id
"""


def read_offers(warehouse: Path) -> list[dict]:
    """Return the offers of the marts, the most recent first."""
    with duckdb.connect(str(warehouse), read_only=True) as connection:
        cursor = connection.execute(OFFERS)
        columns = [column[0] for column in cursor.description]
        return [dict(zip(columns, row)) for row in cursor.fetchall()]


def count_real_offers(offers: list[dict], raw_folder: Path) -> int:
    """Count the offers that the made-up files do not contain.

    An offer is recognised by its link, or by its title when it has none.
    """
    made_up = "\n".join(path.read_text(encoding="utf-8") for path in sorted(raw_folder.glob("*.json*")))
    return sum((offer["offer_url"] or offer["job_title"]) not in made_up for offer in offers)


def font(name: str) -> str:
    """Return a font as text, so that the page needs no other file."""
    return base64.b64encode((WEB / "fonts" / name).read_bytes()).decode()


def fill_template(template: str, offers: list[dict], notice: str = "") -> str:
    """Write the fonts, the notice and the offers into the page."""
    # A title holding "</script>" must not close the script of the page.
    data = json.dumps(offers, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    # The offers go last: a title holding a placeholder must stay as it is.
    for placeholder, value in {
        "__FONT_400__": font("inter-400.woff2"),
        "__FONT_600__": font("inter-600.woff2"),
        "__NOTICE__": notice,
        "__OFFERS__": data,
    }.items():
        template = template.replace(placeholder, value)
    return template


def main() -> int:
    """Write the page of one folder."""
    if len(sys.argv) != 2 or sys.argv[1] not in PAGES:
        print(__doc__)
        return 1
    folder = sys.argv[1]
    offers = read_offers(WAREHOUSE)
    if folder == PUBLIC_FOLDER:
        real = count_real_offers(offers, ROOT / folder / "raw")
        if real:
            print(f"Page not written: {real} of {len(offers)} offers are not made up. Run `make demo` first.")
            return 1
    target = PAGES[folder]
    template = (WEB / "page_template.html").read_text(encoding="utf-8")
    notice = PUBLIC_NOTICE if folder == PUBLIC_FOLDER else ""
    target.write_text(fill_template(template, offers, notice), encoding="utf-8")
    print(f"{target.relative_to(ROOT)}: {len(offers)} offers, {target.stat().st_size / 1e6:.2f} MB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
