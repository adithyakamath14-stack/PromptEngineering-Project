"""Section-heading detection. Run: python -m pytest -q"""
from src.ingestion.chunk import SectionTracker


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
