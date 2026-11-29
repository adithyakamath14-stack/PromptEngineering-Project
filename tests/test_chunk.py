"""Section-heading detection. Run: python -m pytest -q"""
from src.ingestion.chunk import SectionTracker
from src.ingestion.clean import clean_lines


def labels(tracker, lines):
    return [tracker.feed(line, "") for line in lines]


def test_dash_headings_and_backward_numbers():
    t = SectionTracker("rules")
    assert labels(t, ["5. Licence.—(1) text", "6. Fees.—text", "1. Old list item.—x"]) == [
        "Rule 5", "Rule 6", None]


def test_plain_headings_only_when_enabled_and_in_sequence():
    lines = ["1. Short title.—(1) text", "2. Definitions", "1. Name of the applicant", "3. Authorities",
             "9. Unrelated numbered item"]
    assert labels(SectionTracker("rules", plain_headings=True), lines) == [
        "Rule 1", "Rule 2", None, "Rule 3", None]
    assert labels(SectionTracker("rules"), lines)[1:] == [None, None, None, None]


def test_mixed_case_schedule_needs_the_see_line():
    t = SectionTracker("regulation", mixed_schedules=True)
    assert t.feed("Schedule B", "[See regulation 3 (1)]") == "Schedule B"
    assert t.feed("Schedule A", "Not Required") is None           # wrapped table cell
    assert SectionTracker("regulation").feed("Schedule B", "[See regulation 3 (1)]") is None


def test_objects_and_reasons_appendix_ends_the_provisions():
    t = SectionTracker("act")
    assert t.feed("STATEMENT OF OBJECTS AND REASONS", "") == "Statement of Objects and Reasons"
    assert t.feed("2. Definitions.—text", "") is None


def test_article_number_on_its_own_line_is_joined():
    assert clean_lines("Article\n3\nSCOPE\n7\n") == ["Article 3", "SCOPE"]


def test_footnote_mark_is_not_part_of_the_article_number():
    assert SectionTracker("treaty").feed("Article 102", "Fees") == "Article 10"


def test_treaty_headings():
    t = SectionTracker("treaty")
    assert t.feed("Article 9bis", "Recordal") == "Article 9bis"
    assert t.feed("2. The Parties shall.\u2014x", "") is None            # numbered paragraph, not a provision


def test_article_inside_an_annex_keeps_the_annex_label():
    t = SectionTracker("treaty")
    assert t.feed("Annex II", "Part 1") == "Annex II"
    assert t.feed("Article 1", "The claimant party") is None
    assert SectionTracker("treaty").feed("Annex", "to this Protocol") is None     # wrapped sentence
