---
license: cc-by-sa-4.0
language: [en]
pretty_name: "US K–12 Schools — Open Dataset for the AI Era"
size_categories: ["100K<n<1M"]
task_categories: [text-generation]
tags: [education, schools, nces, wikipedia, wikidata, civic-data, k12, united-states, tabular, geospatial]
configs:
  - config_name: articles
    data_files: data/articles/*.parquet
    default: true
  - config_name: schools
    data_files: data/schools/*.parquet
---
<!-- Template: prep_data_publish.py fills every @@token@@ from the build and writes
     the finished card to output/dist/README.md. Edit the prose here, never the
     numbers. -->

# US K–12 Schools — Open Dataset for the AI Era

Encyclopedic text for **every one of the @@rows@@ K–12 schools in the United States**,
ready to use as pretraining text.

Information about American schools is fragmented and unevenly represented in the public
sources that language models learn from. Only about **@@matched_pct@@%** of schools have a
Wikipedia article, and most of those are high schools; for most others, the main public
record is a federal directory listing. This dataset gives every school one consistent,
sourced text record: the school's Wikipedia article where a verified one exists
(**@@wiki_pct@@%** of rows, once unreliable matches are excluded), and otherwise a
paragraph rendered deterministically from public federal data. Every row says where its
text came from.

Alongside the text, the `schools` config gives the same schools as a structured table —
location and coordinates, grades and level, district, locale, enrollment, staffing and
school poverty from NCES; the matched Wikipedia article, its match tier and selected
Wikidata facts — so the coverage gap can be measured, not just read about.

```python
from datasets import load_dataset
articles = load_dataset("SchoolData/us-k12-schools", "articles", split="train")
schools = load_dataset("SchoolData/us-k12-schools", "schools", split="train")
```

The two configs have one row per school in the same `nces_id` order. Join them on
`nces_id` to get the text next to the structured fields. Each joined row keeps the
`license` of its text.

```python
df = schools.to_pandas().merge(
    articles.to_pandas()[["nces_id", "text", "from_wikipedia", "source", "license"]],
    on="nces_id", validate="one_to_one")
rural_high = df[(df.level == "high") & df.locale.str.startswith("Rural", na=False)]
```

## Dataset Summary

| | |
|---|---|
| Rows (one per school) | **@@rows@@** |
| `from_wikipedia = 1` (Wikipedia text) | @@wiki_n@@ (@@wiki_pct@@%) |
| `from_wikipedia = 0` (generated from NCES) | @@nces_n@@ (@@nces_pct@@%) |
| Public / private | @@public@@ / @@private@@ |
| States and territories | @@states@@ |
| Total text | ~@@text_m@@M characters |
| Schools with coordinates | @@coords_n@@ |

Two configs, each one row per school keyed by NCES school ID, with the same IDs in the
same order:

- **`articles`** (default) — the text. Every row has a `text` field; `from_wikipedia` tells
  you where that text came from.
- **`schools`** — the structured record: NCES facts, coordinates, and the Wikipedia/Wikidata
  link. No text; join to `articles` on `nces_id`.

## Data Fields

### `articles`

| Field | Type | Description |
|---|---|---|
| `nces_id` | string | NCES school ID — the primary key, unique across the dataset |
| `name` | string | School name as recorded by NCES |
| `state` | string | Two-letter state or territory code (where the school is located) |
| `sector` | string | `public` (CCD) or `private` (PSS) |
| `text` | string | The school's encyclopedic text |
| `from_wikipedia` | int8 | `1` = text from Wikipedia, `0` = generated from NCES |
| `wikipedia_title` | string | Source article title (`from_wikipedia = 1` only) |
| `wikidata_qid` | string | Wikidata item for the school (`from_wikipedia = 1` only) |
| `wikipedia_revid` | string | Exact source revision id (`from_wikipedia = 1` only) |
| `source` | string | Article URL, or `NCES CCD @@ccd_year@@` / `NCES PSS @@pss_year@@` |
| `license` | string | `CC-BY-SA-4.0` or `CC0-1.0` — see Licensing |
| `match_method` | string | How the article was matched to the school: `nces_id`, `nces_id_stale`, `name_state`, `fuzzy` or `geo` (`from_wikipedia = 1` only; see Limitations) |

### `schools`

Blank values are nulls. Public-school facts are from the **@@ccd_year@@** CCD, private-school
facts from the **@@pss_year@@** PSS.

| Field | Type | Description |
|---|---|---|
| `nces_id` | string | NCES school ID — the primary key, as in `articles` |
| `name` | string | School name as recorded by NCES |
| `state` | string | Two-letter state or territory code |
| `sector` | string | `public` or `private` |
| `school_type` | string | `regular`, `special_education`, `career_technical`, `alternative`; private schools also `montessori`, `special_program`, `early_childhood` |
| `level` | string | NCES's CCD instructional level, applied to the grade span: `elementary` (NCES "primary": lowest grade PK–3, highest PK–8), `middle` (lowest 4–7, highest 4–9), `high` (lowest 7–12, highest 12), `other` (any other span, e.g. K–12, 6–12) |
| `low_grade`, `high_grade` | string | `PK`, `K`, `1`–`12`; public schools also `13`, `UG` (ungraded), `AE` (adult education). Private: lowest and highest grade with enrolled students |
| `charter` | bool | Charter school (public only) |
| `religious_affiliation` | string | `catholic`, `other_religious` or `nonsectarian` (private only) |
| `address`, `city`, `county`, `zip` | string | Location as recorded by NCES |
| `county_fips` | string | Five-digit county FIPS code |
| `latitude`, `longitude` | float64 | NCES geocode (EDGE for public schools, the PSS public-use file for private schools) |
| `locale` | string | NCES locale, e.g. `City, Large`, `Suburban, Small`, `Town, Remote`, `Rural, Fringe` |
| `district`, `nces_district_id` | string | School district and its NCES ID (public only; a charter can be its own district) |
| `enrollment` | int32 | Students enrolled |
| `teachers` | float64 | Full-time-equivalent teachers |
| `free_lunch`, `reduced_lunch` | int32 | Students eligible for free / reduced-price lunch (public only; not reported in every state) |
| `has_wikipedia` | int8 | `1` when the school's `articles` row carries Wikipedia text — the same value as `from_wikipedia` |
| `wikipedia_title`, `wikidata_qid`, `match_method` | string | The matched article, its Wikidata item and the match tier (`has_wikipedia = 1` only) |
| `year_founded` | int16 | Inception year (P571) from the school's Wikidata item — @@founded_n@@ schools |
| `official_website` | string | Official website (P856) from the school's Wikidata item — @@website_n@@ schools |

`year_founded` and `official_website` are filled only through the three most reliable
match tiers (`nces_id`, `nces_id_stale`, `name_state`), and only when Wikidata states them.
They are Wikidata's values, not checked against the school.

## Licensing

**The dataset as a whole is distributed under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).**

It mixes two license regimes, and the per-row `license` field records which applies:

| Rows | Origin | Row license |
|---|---|---|
| `from_wikipedia = 1` | English Wikipedia | `CC-BY-SA-4.0` |
| `from_wikipedia = 0` | NCES CCD / PSS — US federal works, public domain | `CC0-1.0` |

Because Wikipedia text is included, ShareAlike propagates to the combined distribution, so
the whole dataset ships as CC BY-SA 4.0. If you need a permissively licensed subset,
filter it out:

```python
permissive = articles.filter(lambda r: r["from_wikipedia"] == 0)   # @@nces_n@@ rows, CC0-1.0
```

The `schools` config contains no Wikipedia text: its fields come from NCES (public domain)
and Wikidata (CC0), plus article titles as identifiers.

### Wikipedia Attribution

> Rows with `from_wikipedia = 1` contain text derived from English Wikipedia, licensed
> **CC BY-SA 4.0**. Each such row links to its source article via `wikipedia_title` /
> `wikidata_qid` / `wikipedia_revid`; authorship is the article's revision history. Text
> was **extracted and cleaned** — it is the article's prose, not its verbatim wikitext.
> This dataset is redistributed under **CC BY-SA 4.0**.

Concretely, the changes made to Wikipedia content are: the **full article body** was taken
as plain text via the MediaWiki `extracts` API (infoboxes, tables and references are not
part of the extract); the *References*, *External links*, *See also*, *Notes*, *Further
reading* and similar trailing sections were dropped; section headings were removed and
whitespace collapsed to single spaces; and surviving markup — unexpanded `{{templates}}`,
raw `[[wikilinks]]`, and inline `[12]` citation markers — was stripped. Wikipedia content
was retrieved on **@@fetched@@**; `wikipedia_revid` pins the exact revision each row was
taken from.

### Non-Wikipedia rows

The @@nces_n@@ rows with `from_wikipedia = 0` are rendered from NCES public-domain data by a
deterministic template — no language model, no randomness, no inference. Every clause is
optional and appears only when the underlying field exists, so a missing value produces a
shorter sentence rather than a guess. Nothing in these rows is invented.

## Wikipedia Coverage

**Wikipedia coverage is unevenly distributed, and that is the problem this project exists
to document.** The tables below are computed from the `schools` config of this release.
They describe where articles exist; they do not say why. Level matters most — most articles
are about high schools — and the mix of levels differs between locales and between poverty
quartiles (rural areas and towns have a larger share of high schools; high-poverty
quartiles a smaller one), so compare rows within a level column rather than in the "All
levels" column alone. Free/reduced-price lunch counts are missing for many public schools,
concentrated in a few states, so the poverty table under-represents those states.

@@coverage_tables@@

## Limitations & Biases

**Coverage is skewed** (see above). Among states with at least 100 schools, coverage
ranges from @@coverage_low@@ up to @@coverage_high@@. Training on `from_wikipedia = 1`
alone would inherit that skew.

**Generated rows are thin by construction.** They contain only what NCES records —
location, grade range, district, enrollment, staffing, and for private schools religious
affiliation, demographics and facilities. No history, no notable alumni, no local context.
They establish that a school exists and state verifiable facts about it; they are not a
substitute for a written article.

**Wikipedia matching is imperfect.** Articles are linked to NCES schools by Wikidata NCES
ID (@@m_nces_id@@ matches, plus @@m_nces_id_stale@@ through re-issued ids), exact name +
state (@@m_name_state@@), fuzzy name similarity within a state (@@m_fuzzy@@), or the
nearest NCES school within 1 km sharing a name word (@@m_geo@@). Only articles verified as
schools are matched: people, events, districts, networks, colleges, closed schools and
titles that merely redirect to a town page are excluded before matching. Every name-based
match must be consistent with the title's city and with the school's NCES grade span — a
high-school article is never attached to a K–5 school. Articles whose first sentence says
the school *was* something (a closed school) never supply text to a current school
(@@closed_n@@ such matches fell back to generated text, as did @@notext_n@@ matches with a
missing or very short article). Residual risk remains where an article states no level or
place; treat fuzzy- and geo-tier rows as the least reliable part of the dataset. Each
Wikipedia row names its tier in `match_method`, so they can be dropped:

```python
strict = articles.filter(lambda r: r["match_method"] not in ("fuzzy", "geo"))
```

**A few articles describe an institution larger than the school.** Some Catholic parish
schools link to an article covering the parish church and its school together, so the text
includes material about the church. This affects a small number of rows.

**The data is a snapshot.** Public-school figures are from the **@@ccd_year@@** CCD, private
schools from the **@@pss_year@@** PSS; Wikipedia text was retrieved @@fetched@@. Schools
open, close, and merge; enrollment moves.

**Text length varies by source.** Median @@median_wiki@@ characters for Wikipedia rows (full
articles), @@median_nces@@ for generated rows.

## Provenance & Fiscal Host

| Source | Contributes | Original license |
|---|---|---|
| NCES Common Core of Data (CCD) @@ccd_year@@ + EDGE geocodes | Public school records | US federal work, public domain |
| NCES Private School Survey (PSS) @@pss_year@@ | Private school records | US federal work, public domain |
| Wikidata | NCES ID linkage, QIDs | CC0 |
| English Wikipedia | Article text for @@wiki_n@@ schools | CC BY-SA 4.0 |

This is a non-profit, community-verified civic data project, fiscally sponsored by
**Hack Club Bank**, a 501(c)(3) organization.

## Reproducing this release

Every stage of this dataset — the NCES build, the Wikipedia crawl and matcher, and the
release build — is open source at **[github.com/bxshan/SchoolData](https://github.com/bxshan/SchoolData)**.
Given the same inputs the build is deterministic (no model, no randomness);
`build_manifest.json` in the release records the source commit, the sha256 of every input
and the list of released files.

```bash
git clone https://github.com/bxshan/SchoolData && cd SchoolData/data
git lfs pull                                   # data CSVs are stored in Git LFS

# NCES masters (public from bulk files, private from the PSS search export)
python nces_crawl/build_from_bulk.py --download
python nces_crawl/download_schools.py --type private
python nces_crawl/combine_all_schools.py

# Wikipedia: crawl -> enrich -> match -> article text
python wiki_crawl/crawl_k12_schools.py --include-defunct
python wiki_crawl/enrich_schools.py
python data_publish/match_wiki_nces.py
python wiki_crawl/fetch_article_text.py --matches data_publish/output/wiki_nces_matches.csv

# Release
python data_publish/prep_data_publish.py       # renders NCES text; -> output/dist/
python data_publish/validate_publish.py --expect-rows 120000
```

`prep_data_publish.py --state CA` builds a single-state slice; `--skip-match` builds the
NCES-only subset with no Wikipedia join. See `CHANGELOG.md` for the inputs behind each
version.

## Citation

```bibtex
@misc{us_k12_schools,
  title  = {US K--12 Schools: An Open Dataset for the AI Era},
  author = {Shan, Boxuan and {The School Data Project}},
  year   = {2026},
  url    = {https://huggingface.co/datasets/SchoolData/us-k12-schools},
  note   = {CC BY-SA 4.0. Contains text from English Wikipedia.}
}
```
