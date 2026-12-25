# Author: Boxuan Shan, with support from Claude (Anthropic)
"""The `schools` config of the us-k12-schools release, and the coverage tables
the dataset card reports from it.

One row per NCES school, the same ids as the `articles` config. Every field
comes from NCES (public domain) or Wikidata (CC0); no Wikipedia text. The
Wikipedia columns mirror the `articles` row: they are set exactly when that row
carries Wikipedia text (`has_wikipedia == from_wikipedia`).

Grades follow generate_article.py, so the table and the rendered NCES text
show the same span: public grades from the CCD codes, private grades from the
first and last grade with enrolled students. Level applies NCES's CCD
instructional-level rule to that span, for both sectors.
"""

import csv
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "nces_crawl"))
from generate_article import (GRADE_ORDER, _private_grades,  # noqa: E402
                              _public_grades)

# (name, pyarrow type name) in release order; the dataset card documents each.
SCHOOL_FIELDS = [
    ("nces_id", "string"), ("name", "string"), ("state", "string"), ("sector", "string"),
    ("school_type", "string"), ("level", "string"),
    ("low_grade", "string"), ("high_grade", "string"),
    ("charter", "bool"), ("religious_affiliation", "string"),
    ("address", "string"), ("city", "string"), ("county", "string"),
    ("county_fips", "string"), ("zip", "string"),
    ("latitude", "float64"), ("longitude", "float64"), ("locale", "string"),
    ("district", "string"), ("nces_district_id", "string"),
    ("enrollment", "int32"), ("teachers", "float64"),
    ("free_lunch", "int32"), ("reduced_lunch", "int32"),
    ("has_wikipedia", "int8"), ("wikipedia_title", "string"),
    ("wikidata_qid", "string"), ("match_method", "string"),
    ("year_founded", "int16"), ("official_website", "string"),
]
SCHOOL_FIELD_NAMES = [f for f, _ in SCHOOL_FIELDS]

LEVELS = ("elementary", "middle", "high", "other")
MATCH_METHODS = ("nces_id", "nces_id_stale", "name_state", "fuzzy", "geo")
# Matcher tiers trusted enough to carry Wikidata facts onto a school (the same
# rule as website/pipeline/build_dataset.py's WIKIDATA_METHODS).
WIKIDATA_METHODS = {"nces_id", "nces_id_stale", "name_state"}

PUBLIC_TYPE = {"Regular": "regular", "Special Education": "special_education",
               "Vocational": "career_technical", "Other/Alternative": "alternative"}
PSS_TYPE = {"1": "regular", "2": "montessori", "3": "special_program",
            "4": "special_education", "5": "career_technical", "6": "alternative",
            "7": "early_childhood"}
PSS_RELIG = {"1": "catholic", "2": "other_religious", "3": "nonsectarian"}
# PSS's own level code, used only when no grade has enrolled students.
PSS_LEVEL = {"1": "elementary", "2": "high", "3": "other"}
LOCALE_CODE = {
    "11": "City, Large", "12": "City, Midsize", "13": "City, Small",
    "21": "Suburban, Large", "22": "Suburban, Midsize", "23": "Suburban, Small",
    "31": "Town, Fringe", "32": "Town, Distant", "33": "Town, Remote",
    "41": "Rural, Fringe", "42": "Rural, Distant", "43": "Rural, Remote",
}


def _int(v):
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return int(round(f)) if math.isfinite(f) and f >= 0 else None


def _float(v):
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return f if math.isfinite(f) and f >= 0 else None


def _str(v):
    v = (v or "").strip()
    return v or None


def grade_level(lo, hi):
    """NCES CCD instructional level from a normalized grade span:
    elementary (NCES "primary") = lowest grade PK-3 and highest PK-8;
    middle = lowest 4-7 and highest 4-9; high = lowest 7-12 and highest 12;
    other = any other span (e.g. K-12, 6-12, grade 13). None when a grade is
    not PK/K/1-13 (blank, ungraded, adult education)."""
    idx = {g: i for i, g in enumerate(GRADE_ORDER + ["13"])}
    li, hi_i = idx.get(lo), idx.get(hi)
    if li is None or hi_i is None:
        return None
    if li <= idx["3"] and hi_i <= idx["8"]:
        return "elementary"
    if idx["4"] <= li <= idx["7"] and idx["4"] <= hi_i <= idx["9"]:
        return "middle"
    if li >= idx["7"] and hi_i == idx["12"]:
        return "high"
    return "other"


def school_record(r, coords=None):
    """One master row (+ its coordinates) -> the NCES part of a `schools` row."""
    public = r["sector"] == "public"
    lo, hi = _public_grades(r) if public else _private_grades(r)
    level = grade_level(lo, hi)
    if level is None and not public:
        level = PSS_LEVEL.get((r.get("PSS_LEVEL") or "").strip())
    lat, lon, fips = coords or (None, None, None)
    charter = (r.get("Charter") or "").strip()
    return {
        "nces_id": r["school_id"].strip(), "name": r["school_name"],
        "state": r["state"], "sector": r["sector"],
        "school_type": (PUBLIC_TYPE.get((r.get("type") or "").strip()) if public
                        else PSS_TYPE.get((r.get("type") or "").strip())),
        "level": level, "low_grade": lo or None, "high_grade": hi or None,
        "charter": ({"Yes": True, "No": False}.get(charter) if public else None),
        "religious_affiliation": (None if public else
                                  PSS_RELIG.get((r.get("PSS_RELIG") or "").strip())),
        "address": _str(r.get("address")), "city": _str(r.get("city")),
        "county": _str(r.get("county")), "county_fips": fips or None,
        "zip": _str(r.get("zip")), "latitude": lat, "longitude": lon,
        "locale": (_str(r.get("Locale")) if public
                   else LOCALE_CODE.get((r.get("PSS_LOCALE") or "").strip())),
        "district": _str(r.get("District")) if public else None,
        "nces_district_id": _str(r.get("NCES District ID")) if public else None,
        "enrollment": _int(r.get("total_students")),
        "teachers": _float(r.get("teachers")),
        "free_lunch": _int(r.get("Free Lunch")) if public else None,
        "reduced_lunch": _int(r.get("Reduced Lunch")) if public else None,
    }


def load_master(path):
    """NCES master -> {nces_id: row}; first occurrence wins."""
    out = {}
    with open(path, newline="", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            sid = r["school_id"].strip()
            if sid and sid not in out:
                out[sid] = r
    return out


def load_coords(path):
    """school_coordinates.csv -> {nces_id: (lat, lon, county_fips)}."""
    out = {}
    with open(path, newline="", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            try:
                out.setdefault(r["school_id"].strip(),
                               (float(r["lat"]), float(r["lon"]), r["county_fips"].strip()))
            except (TypeError, ValueError):
                continue
    return out


def load_wikidata_facts(enriched_path):
    """Wikidata QID -> {year_founded, official_website} from the enrich pass
    (schools_enriched.csv columns `founded`, `website`). Empty facts left out."""
    if not enriched_path or not os.path.exists(enriched_path):
        return {}
    csv.field_size_limit(sys.maxsize)
    out = {}
    with open(enriched_path, newline="", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            qid = (r.get("wikidata_qid") or "").strip()
            if not qid or r.get("validation") != "school":
                continue
            facts = {}
            founded = (r.get("founded") or "").strip()
            if founded.isdigit() and 1500 <= int(founded) <= 2100:
                facts["year_founded"] = int(founded)
            site = (r.get("website") or "").strip()
            if site.startswith(("http://", "https://")):
                facts["official_website"] = site
            if facts:
                out[qid] = facts
    return out


def build_school_rows(master, coords, article_rows, matches, wikidata):
    """`schools` rows in `articles` order.

    master: {nces_id: master row}; coords: {nces_id: (lat, lon, fips)};
    article_rows: the built `articles` rows (decides has_wikipedia);
    matches: {nces_id: {method, ...}}; wikidata: {qid: facts}."""
    out = []
    for a in article_rows:
        sid = a["nces_id"]
        row = school_record(master[sid], coords.get(sid))
        wiki = a["from_wikipedia"] == 1
        method = (matches.get(sid) or {}).get("method") or None
        facts = (wikidata.get(a["wikidata_qid"], {})
                 if wiki and method in WIKIDATA_METHODS else {})
        row.update({
            "has_wikipedia": 1 if wiki else 0,
            "wikipedia_title": a["wikipedia_title"] or None,
            "wikidata_qid": a["wikidata_qid"] or None,
            "match_method": method if wiki else None,
            "year_founded": facts.get("year_founded"),
            "official_website": facts.get("official_website"),
        })
        out.append(row)
    return out


# --- coverage --------------------------------------------------------------

LOCALE_TYPES = ("City", "Suburban", "Town", "Rural")


def frl_share(r):
    """Free + reduced-price lunch eligible / enrollment, public schools only;
    None when not reported or inconsistent (share above 1)."""
    if r["sector"] != "public" or not r["enrollment"]:
        return None
    if r["free_lunch"] is None or r["reduced_lunch"] is None:
        return None
    s = (r["free_lunch"] + r["reduced_lunch"]) / r["enrollment"]
    return s if s <= 1 else None


def quartile_cuts(values):
    """Three cut points splitting sorted values into four equal-count groups."""
    v = sorted(values)
    if len(v) < 4:
        return []
    return [v[len(v) * k // 4] for k in (1, 2, 3)]


def _quartile(x, cuts):
    return 1 + sum(x >= c for c in cuts)


def coverage(rows):
    """Wikipedia coverage (share of schools with `has_wikipedia`) cut by level,
    sector, locale type, public-school poverty quartile and state.

    Returns {"total": (n, w), "by_level": {level: (n, w)}, "level_sector":
    {(level, sector): (n, w)}, "locale": {(locale, level): (n, w)},
    "poverty": {(q, level): (n, w)}, "poverty_cuts": [...], "poverty_n": int,
    "public_n": int, "state": {state: (n, w)}}; level "all" is every level."""
    def add(d, key, w):
        n0, w0 = d.get(key, (0, 0))
        d[key] = (n0 + 1, w0 + w)

    shares = {id(r): frl_share(r) for r in rows}
    cuts = quartile_cuts(s for s in shares.values() if s is not None)
    out = {"total": (0, 0), "by_level": {}, "level_sector": {}, "locale": {},
           "poverty": {}, "state": {}, "poverty_cuts": cuts,
           "poverty_n": sum(s is not None for s in shares.values()),
           "public_n": sum(r["sector"] == "public" for r in rows)}
    for r in rows:
        w = r["has_wikipedia"]
        lv = r["level"] or "unknown"
        n0, w0 = out["total"]
        out["total"] = (n0 + 1, w0 + w)
        add(out["by_level"], lv, w)
        add(out["level_sector"], (lv, r["sector"]), w)
        add(out["state"], r["state"], w)
        loc = (r["locale"] or "").split(",")[0]
        if loc in LOCALE_TYPES:
            add(out["locale"], (loc, "all"), w)
            add(out["locale"], (loc, lv), w)
        s = shares[id(r)]
        if s is not None and cuts:
            q = _quartile(s, cuts)
            add(out["poverty"], (q, "all"), w)
            add(out["poverty"], (q, lv), w)
    return out


def _pct(nw):
    n, w = nw
    return f"{100 * w / n:.1f}%" if n else "—"


def _cell(d, key, min_n=30):
    n, w = d.get(key, (0, 0))
    return _pct((n, w)) if n >= min_n else "—"


def coverage_markdown(cov, state_names=None):
    """The card's coverage section body: four Markdown tables (state table
    collapsed). Cells over fewer than 30 schools show a dash."""
    state_names = state_names or {}
    lines = []
    cols = ["all"] + list(LEVELS)
    head = "| | All levels | Elementary | Middle | High | Other |"
    rule = "|---|---|---|---|---|---|"

    lines += ["**By level and sector** — share of schools whose row carries Wikipedia text.",
              "", "| Level | Schools | With article | Coverage | Public | Private |",
              "|---|---|---|---|---|---|"]
    for lv in list(LEVELS) + ["unknown"]:
        if lv not in cov["by_level"]:
            continue
        n, w = cov["by_level"][lv]
        lines.append(f"| {lv.capitalize()} | {n:,} | {w:,} | {_pct((n, w))} | "
                     f"{_cell(cov['level_sector'], (lv, 'public'))} | "
                     f"{_cell(cov['level_sector'], (lv, 'private'))} |")
    n, w = cov["total"]
    lines += [f"| **All** | {n:,} | {w:,} | {_pct((n, w))} | "
              f"{_pct(_sum_sector(cov, 'public'))} | {_pct(_sum_sector(cov, 'private'))} |", ""]

    lines += ["**By locale, within level** (NCES locale type; public and private schools).",
              "", head.replace("| |", "| Locale |"), rule]
    for loc in LOCALE_TYPES:
        lines.append(f"| {loc} | " + " | ".join(_cell(cov["locale"], (loc, c)) for c in cols) + " |")
    lines.append("")

    cuts = cov["poverty_cuts"]
    if cuts:
        bounds = [0.0] + cuts + [1.0]
        lines += [f"**By school poverty, within level** — public schools only, in quartiles of "
                  f"the share of students eligible for free or reduced-price lunch "
                  f"({cov['poverty_n']:,} of {cov['public_n']:,} public schools report it).",
                  "", head.replace("| |", "| Free/reduced-price lunch |"), rule]
        names = ["Q1 (lowest poverty)", "Q2", "Q3", "Q4 (highest poverty)"]
        for q in range(1, 5):
            label = f"{names[q - 1]}, {100 * bounds[q - 1]:.0f}–{100 * bounds[q]:.0f}%"
            lines.append(f"| {label} | " +
                         " | ".join(_cell(cov["poverty"], (q, c)) for c in cols) + " |")
        lines.append("")

    lines += ["<details><summary><b>By state</b> (highest coverage first)</summary>", "",
              "| State | Schools | With article | Coverage |", "|---|---|---|---|"]
    for st, (n, w) in sorted(cov["state"].items(), key=lambda kv: (-kv[1][1] / kv[1][0], kv[0])):
        lines.append(f"| {state_names.get(st, st)} | {n:,} | {w:,} | {_pct((n, w))} |")
    lines += ["", "</details>"]
    return "\n".join(lines)


def _sum_sector(cov, sector):
    n = sum(v[0] for (lv, s), v in cov["level_sector"].items() if s == sector)
    w = sum(v[1] for (lv, s), v in cov["level_sector"].items() if s == sector)
    return n, w


def write_parquet(path, rows):
    import pyarrow as pa
    import pyarrow.parquet as pq
    schema = pa.schema([(f, pa.bool_() if t == "bool" else getattr(pa, t)())
                        for f, t in SCHOOL_FIELDS])
    os.makedirs(os.path.dirname(path), exist_ok=True)
    pq.write_table(pa.table({f: [r[f] for r in rows] for f in SCHOOL_FIELD_NAMES},
                            schema=schema), path)
    return path
