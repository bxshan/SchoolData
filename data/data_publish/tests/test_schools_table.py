# Author: Boxuan Shan, with support from Claude (Anthropic)
# data_publish/tests/test_schools_table.py
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import prep_data_publish as p
import schools_table as st
import validate_publish as v


def public(**kw):
    base = {"school_id": "010000500870", "school_name": "ALBERTVILLE MIDDLE SCHOOL",
            "state": "AL", "sector": "public", "type": "Regular",
            "low_grade": "07", "high_grade": "08", "Charter": "No",
            "address": "600 E Alabama Ave", "city": "Albertville",
            "county": "Marshall County", "zip": "35950", "Locale": "Town, Distant",
            "District": "Albertville City", "NCES District ID": "0100005",
            "total_students": "849", "teachers": "43.50",
            "Free Lunch": "562", "Reduced Lunch": "0"}
    return {**base, **kw}


def private(**kw):
    base = {"school_id": "A9100001", "school_name": "ST MARY SCHOOL", "state": "AL",
            "sector": "private", "type": "1", "PSS_RELIG": "1", "PSS_LOCALE": "21",
            "PSS_LEVEL": "1", "PSS_ENROLL_K": "20", "PSS_ENROLL_1": "18",
            "PSS_ENROLL_5": "15", "total_students": "53", "teachers": "6",
            "city": "Mobile", "county": "Mobile County"}
    return {**base, **kw}


def test_grade_level_follows_nces_ccd_rule():
    assert st.grade_level("PK", "5") == "elementary"
    assert st.grade_level("PK", "PK") == "elementary"
    assert st.grade_level("K", "6") == "elementary"
    assert st.grade_level("K", "8") == "elementary"
    assert st.grade_level("6", "8") == "middle"
    assert st.grade_level("7", "9") == "middle"
    assert st.grade_level("9", "12") == "high"
    assert st.grade_level("7", "12") == "high"
    assert st.grade_level("9", "10") == "other"          # high grade must be 12
    assert st.grade_level("9", "13") == "other"
    assert st.grade_level("K", "12") == "other"
    assert st.grade_level("6", "12") == "other"
    assert st.grade_level("4", "5") == "middle"
    assert st.grade_level("", "") is None
    assert st.grade_level("UG", "UG") is None


def test_public_record():
    r = st.school_record(public(), (34.26, -86.21, "01095"))
    assert r["level"] == "middle" and (r["low_grade"], r["high_grade"]) == ("7", "8")
    assert r["school_type"] == "regular" and r["charter"] is False
    assert r["locale"] == "Town, Distant" and r["religious_affiliation"] is None
    assert r["enrollment"] == 849 and r["teachers"] == 43.5
    assert (r["free_lunch"], r["reduced_lunch"]) == (562, 0)
    assert (r["latitude"], r["longitude"], r["county_fips"]) == (34.26, -86.21, "01095")
    assert r["nces_district_id"] == "0100005"


def test_public_blanks_are_nulls():
    r = st.school_record(public(low_grade="", high_grade="", Charter="", teachers="",
                                **{"Free Lunch": "", "Reduced Lunch": "-1"}))
    assert r["level"] is None and r["low_grade"] is None and r["charter"] is None
    assert r["teachers"] is None and r["free_lunch"] is None and r["reduced_lunch"] is None
    assert r["latitude"] is None and r["county_fips"] is None


def test_private_record_uses_enrolled_grades_and_pss_codes():
    r = st.school_record(private())
    assert (r["low_grade"], r["high_grade"], r["level"]) == ("K", "5", "elementary")
    assert r["religious_affiliation"] == "catholic" and r["locale"] == "Suburban, Large"
    assert r["charter"] is None and r["district"] is None and r["free_lunch"] is None
    # no enrolled grades -> PSS's own level code
    bare = st.school_record(private(PSS_ENROLL_K="", PSS_ENROLL_1="", PSS_ENROLL_5="",
                                    PSS_LEVEL="3"))
    assert bare["low_grade"] is None and bare["level"] == "other"


def article(sid, wiki=False, qid="", method=""):
    return {"nces_id": sid, "from_wikipedia": 1 if wiki else 0,
            "wikipedia_title": "T " + sid if wiki else "", "wikidata_qid": qid,
            "match_method": method}


def test_wikidata_facts_only_on_trusted_tiers_and_wiki_rows():
    master = {"1": public(school_id="1"), "2": public(school_id="2"),
              "3": public(school_id="3")}
    arts = [article("1", True, "Q1", "nces_id"), article("2", True, "Q2", "fuzzy"),
            article("3")]
    matches = {"1": {"method": "nces_id"}, "2": {"method": "fuzzy"},
               "3": {"method": "name_state"}}          # matched, but text not used
    facts = {"Q1": {"year_founded": 1924, "official_website": "https://a.org"},
             "Q2": {"year_founded": 1950}}
    rows = st.build_school_rows(master, {}, arts, matches, facts)
    assert [r["has_wikipedia"] for r in rows] == [1, 1, 0]
    assert rows[0]["year_founded"] == 1924 and rows[0]["official_website"] == "https://a.org"
    assert rows[1]["match_method"] == "fuzzy" and rows[1]["year_founded"] is None
    assert rows[2]["match_method"] is None and rows[2]["wikipedia_title"] is None


def test_load_wikidata_facts(tmp_path):
    f = tmp_path / "enriched.csv"
    f.write_text("wikidata_qid,validation,founded,website\n"
                 "Q1,school,1924,http://a.org\nQ2,school,,ftp://x\n"
                 "Q3,person,1900,http://b.org\nQ4,school,190,\n")
    assert st.load_wikidata_facts(str(f)) == {
        "Q1": {"year_founded": 1924, "official_website": "http://a.org"}}


def row(level, wiki, sector="public", locale="City, Large", frl=None, state="AL"):
    enr = 100
    return {"level": level, "has_wikipedia": wiki, "sector": sector, "locale": locale,
            "state": state, "enrollment": enr,
            "free_lunch": frl if frl is None else frl, "reduced_lunch": None if frl is None else 0}


def test_coverage_counts_and_quartiles():
    rows = ([row("high", 1, frl=10), row("high", 0, frl=20),
             row("elementary", 0, frl=60, locale="Rural, Remote"),
             row("elementary", 1, frl=90, locale="Rural, Remote")] +
            [row("middle", 0, sector="private", locale="Suburban, Small", state="CA")])
    cov = st.coverage(rows)
    assert cov["total"] == (5, 2)
    assert cov["by_level"]["high"] == (2, 1)
    assert cov["level_sector"][("middle", "private")] == (1, 0)
    assert cov["locale"][("Rural", "elementary")] == (2, 1)
    assert cov["poverty_n"] == 4 and cov["public_n"] == 4
    assert sum(n for (q, lv), (n, w) in cov["poverty"].items() if lv == "all") == 4
    assert cov["state"]["CA"] == (1, 0)
    md = st.coverage_markdown(cov, {"AL": "Alabama"})
    assert "| Alabama | 4 | 2 | 50.0% |" in md and "Q4 (highest poverty)" in md


def test_frl_share_rejects_inconsistent_counts():
    assert st.frl_share(row("high", 0, frl=50)) == 0.5
    assert st.frl_share(row("high", 0, frl=150)) is None
    assert st.frl_share(row("high", 0, sector="private", frl=50)) is None


def test_release_tree_passes_the_gate(tmp_path):
    """write_release -> the schools and manifest checks of validate_publish."""
    master = {"1": public(school_id="1"), "2": private(school_id="2")}
    arts, _ = p.build_rows(
        {"1": {"name": "ALBERTVILLE MIDDLE SCHOOL", "state": "AL", "sector": "public",
               "text": "NCES text."},
         "2": {"name": "ST MARY SCHOOL", "state": "AL", "sector": "private",
               "text": "NCES text."}},
        {"1": {"pageid": "7", "title": "Albertville Middle School", "qid": "Q1",
               "url": "", "method": "nces_id"}},
        {"7": {"title": "Albertville Middle School", "revid": 5,
               "text": "Albertville Middle School is a public middle school in Alabama."}},
        min_chars=10, state=None)
    assert arts[0]["match_method"] == "nces_id" and arts[1]["match_method"] == ""
    coords = {"1": (34.26, -86.21, "01095"), "2": (30.69, -88.04, "01097")}
    schools = st.build_school_rows(master, coords, arts, {"1": {"method": "nces_id"}},
                                   {"Q1": {"year_founded": 1924}})
    dist = tmp_path / "dist"
    p.write_release(str(dist), arts, schools, "---\ncard\n",
                    {"summary": {"rows": 2, "from_wikipedia_1": 1}}, shards=1)
    assert not (dist / "articles.jsonl").exists()
    man = json.loads((dist / "build_manifest.json").read_text())
    assert "data/schools/schools-00000-of-00001.parquet" in man["files"]

    g = v.Gate()
    read, _ = v.read_release(str(dist / "data" / "articles"))
    v.check_schools(g, read, str(dist / "data" / "schools"))
    v.check_manifest(g, read, str(dist))
    assert g.failed == 0
