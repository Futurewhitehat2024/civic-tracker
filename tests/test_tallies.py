"""Per-party vote tallies come from the official vote file, not a guess."""

import json
from pathlib import Path

from scrapers.sources.house_votes import parse_house_vote
from scrapers.sources.senate_votes import parse_senate_vote
from scrapers.validate import validate_federal

FIXTURES = Path(__file__).parent / "fixtures"

HOUSE_WITH_PARTIES = """<?xml version="1.0" encoding="utf-8"?>
<rollcall-vote>
  <vote-metadata>
    <rollcall-num>100</rollcall-num>
    <vote-question>On Passage</vote-question>
    <vote-result>Passed</vote-result>
    <action-date>12-Nov-2025</action-date>
    <vote-totals>
      <totals-by-party>
        <party>Republican</party>
        <yea-total>216</yea-total>
        <nay-total>2</nay-total>
        <present-total>0</present-total>
        <not-voting-total>2</not-voting-total>
      </totals-by-party>
      <totals-by-party>
        <party>Democratic</party>
        <yea-total>0</yea-total>
        <nay-total>212</nay-total>
        <present-total>0</present-total>
        <not-voting-total>1</not-voting-total>
      </totals-by-party>
      <totals-by-vote>
        <yea-total>216</yea-total>
        <nay-total>214</nay-total>
        <present-total>0</present-total>
        <not-voting-total>3</not-voting-total>
      </totals-by-vote>
    </vote-totals>
  </vote-metadata>
</rollcall-vote>
"""

SENATE_WITH_MEMBERS = """<?xml version="1.0" encoding="UTF-8"?>
<roll_call_vote>
  <vote_number>50</vote_number>
  <vote_date>November 12, 2026,  03:21 PM</vote_date>
  <vote_title>On the Motion</vote_title>
  <vote_result_text>Agreed to</vote_result_text>
  <members>
    <member>
      <member_full>Example One (D-MD)</member_full>
      <party>D</party>
      <vote_cast>Yea</vote_cast>
    </member>
    <member>
      <member_full>Example Two (R-TX)</member_full>
      <party>R</party>
      <vote_cast>Nay</vote_cast>
    </member>
    <member>
      <member_full>Example Three (I-ME)</member_full>
      <party>I</party>
      <vote_cast>Not Voting</vote_cast>
    </member>
  </members>
</roll_call_vote>
"""


def test_house_party_rows_become_tallies() -> None:
    item = parse_house_vote(HOUSE_WITH_PARTIES, 2025, 100)
    assert item["partyTallies"]["republican"] == {
        "yea": 216,
        "nay": 2,
        "present": 0,
        "notVoting": 2,
    }
    assert item["partyTallies"]["democratic"]["nay"] == 212
    assert item["partyTallies"]["democratic"]["yea"] == 0
    stored = validate_federal(item)
    assert stored["partyTallies"]["republican"]["yea"] == 216


def test_house_vote_without_party_rows_omits_tallies() -> None:
    xml = (FIXTURES / "house_roll.xml").read_text(encoding="utf-8")
    item = parse_house_vote(xml, 2026, 323)
    assert "partyTallies" not in item
    assert "partyTallies" not in validate_federal(item)


def test_senate_tallies_count_official_casts_and_drop_names() -> None:
    item = parse_senate_vote(SENATE_WITH_MEMBERS, 119, 2, 50)
    assert item["partyTallies"]["democratic"]["yea"] == 1
    assert item["partyTallies"]["republican"]["nay"] == 1
    assert item["partyTallies"]["independent"]["notVoting"] == 1
    blob = json.dumps(validate_federal(item))
    assert "Example One" not in blob
    assert "member_full" not in blob


def test_senate_vote_without_members_omits_tallies() -> None:
    xml = (FIXTURES / "senate_vote.xml").read_text(encoding="utf-8")
    item = parse_senate_vote(xml, 119, 2, 262)
    assert "partyTallies" not in item


def test_party_tallies_reject_a_negative_count() -> None:
    item = parse_house_vote(HOUSE_WITH_PARTIES, 2025, 100)
    item["partyTallies"]["republican"]["yea"] = -1
    try:
        validate_federal(item)
    except ValueError as exc:
        assert "non-negative" in str(exc)
    else:
        raise AssertionError("expected ValueError")
