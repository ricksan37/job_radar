# job_radar

Job offers from France Travail and from job alert emails, cleaned with dbt into one table and filtered on a local page.

[Try the page](https://ricksan37.github.io/job_radar/demo.html) with made-up offers, in French.

**Status: all five steps are done.**

## Why

[France Data Market](https://github.com/ricksan37/france_data_market) reads one source, the France Travail API. Many employers do not show up there, and about a third of the offers hide their name. Job alert emails show other employers, but the same offer comes back in email after email, and two job boards do not write it the same way.

job_radar puts both sources in one table, one line per offer, and keeps where each offer came from.

## Steps

1. **Done.** Collect the alert emails (LinkedIn, Indeed, Hellowork) from Gmail with read-only access, and extract the title, the company, the city, and the contract or salary when the email gives them.
2. **Done.** Add the France Travail offers, then clean and deduplicate everything with dbt.
3. **Done.** Describe the employers (size and founding year from SIRENE, the French company register, and latest known funding round from [Startup Atlas](https://github.com/ricksan37/startup_atlas)) and find the city, department and region of each offer.
4. **Done.** Filter the offers on a local HTML page, newest first: words of the title, place, contract, senior roles, company size and tools. Offers get no score. Missing information is written as unknown: under each filter, a box counts the offers that lack it, and keeps or hides them.
5. **Done.** Compare the employers seen in each source. On 27 December 2026, 8 of 267 employers with a data offer appeared both on France Travail and in my alert emails. It is a minimum, since many France Travail offers hide the employer.

## Try it

Python 3.10 or later, dbt 2 with DuckDB.

```sh
make setup
make demo
```

`make demo` reads the made-up emails of `examples/`, builds and tests the dbt models, then writes `docs/demo.html`, which opens in a browser without a server. The reader fails when an email holds more offers than were read, so a change of layout cannot go unnoticed.

`make emails` collects your own alerts. It needs a Google OAuth client, as explained at the top of `extract/fetch_emails.py`; the demo does not.

A private repository runs the same commands every day with GitHub Actions: new emails, France Travail offers, new employers in SIRENE, dbt models and tests, then the page. The real data and the keys stay there, and never reach this repository.

## Models

| Model | One row per |
|---|---|
| `stg_alert_emails__shown_offers` | offer shown in one email |
| `stg_france_travail__job_offer_pulls` | offer in one France Travail pull |
| `stg_france_travail__job_offers` | offer online at the latest France Travail pull |
| `stg_startup_atlas__companies` | company of Startup Atlas |
| `stg_sirene__candidates` | company that SIRENE proposes for an employer name |
| `stg_geo__communes` | French commune, with its department and region |
| `int_listings_unioned` | listing: an offer of either source, with the same columns |
| `int_listings_keyed` | the same, with the key of the offer it stands for |
| `int_employers_sirene_matched` | employer whose SIRENE company could be chosen |
| `int_locations_matched` | location as written in the offers, with the place found for it |
| `fct_offers` | offer, with the job boards where it was found and its first and last dates |
| `bridge_offer_tools` | tool found in an offer, from the list in `seeds/tools.csv` |
| `dim_companies` | employer named in at least one offer, with its size, founding year and latest funding |
| `dim_locations` | place named in the offers: a city, or else a department or a region |
| `dim_day` | day, from the first offer listed to the last |
| `dim_job_offer_versions` | version of a France Travail offer: a change of title, place, contract, experience or salary opens a new one |

Four metrics are defined with the dbt Semantic Layer in `models/marts/_marts__models.yml`: data offers, employers, employers seen in both sources, and share of offers without an employer. Any tool that reads them counts the same way.

Two listings are the same offer when the company, the title and the city match, once case, accents, gender marks and department numbers are removed. The same job open in two cities counts as two offers. Titles that are only close stay apart: a visible duplicate costs less than two jobs merged into one.

## Data

| Folder | Content | In this repository |
|---|---|---|
| `data/` | Real emails, real offers | No, ignored by Git |
| `examples/` | Made-up emails and offers, in the same format | Yes |

The code is the same for both. The recipient's address, sign-in links and tracking links are removed before an email is written to `data/`. Only totals computed from the real data are published. Both runs share one DuckDB file, so the script that writes the page refuses to write the public one when an offer is not found in `examples/`.

Funding rounds come from the [Tech.eu Funding Explorer](https://funding.tech.eu) (CC BY 4.0), through Startup Atlas. Company sizes and registration dates come from Insee's SIRENE register (Licence Ouverte 2.0), through the [API Recherche d'entreprises](https://recherche-entreprises.api.gouv.fr). Cities, departments and regions come from Insee's official geographic code (Licence Ouverte 2.0), through the API Découpage administratif and Startup Atlas.

## Limits

- Alert emails follow the searches they were set up with. They do not describe the whole job market, and their counts are never added to those of France Travail.
- Some emails are cut short: one LinkedIn alert announced 37 offers and listed 6.
- Emails rarely give the salary or the remote work policy. Their tools are read in the title, or in a single sentence for Indeed, while France Travail gives the full text. A tool missing from an email offer is therefore unknown, not absent.
- About a third of the France Travail offers do not name the employer. They are never merged with another one, so the overlap between the two sources is a minimum.
- Employers are matched with SIRENE and Startup Atlas on their name alone. When several companies share a name and none stands out, the size stays unknown. An employer missing from Startup Atlas may still have raised funds.
- A city name shared by several communes is only placed when the offer also gives the department. Places abroad, "France" and "Télétravail" stay unknown.
- Some offers name an intermediary, such as a freelance platform or a recruitment service, instead of the company that hires.

## What you can reuse

- [Alert email reader](extract/parse_emails.py): it turns job alert emails in French from LinkedIn, Indeed and Hellowork into one line per offer. It fails when an email holds more offers than were read.
- [Matching keys](macros/offer_keys.sql): dbt macros for DuckDB that give the same key to a title or a city written differently on two job boards.
- [Made-up data](examples/): run `make demo` to try everything without an account.

## Licence

The code is under the [MIT licence](LICENSE). The data keeps the licences of its sources, listed under [Data](#data). The Inter typeface is under the SIL Open Font License.
