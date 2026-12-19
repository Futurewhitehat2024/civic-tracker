"""Data stories counted from the public federal feed."""

from pathlib import Path

from scripts.site_build.policy import load_policy
from scripts.site_build.records import collect_records
from scripts.site_build.stories import build_story_pages

ROOT = Path(__file__).resolve().parents[1]
POLICY = load_policy(ROOT / "scripts" / "site_build" / "source_policy.json")
AS_OF = "2026-12-04T16:36:24-05:00"
BANNED = ("coming soon", "beta soon", "launching", "sign up", "accuracy", "forecast")


def _item(**overrides) -> dict:
    base = {
        "id": "house-vote-1",
        "kind": "vote",
        "title": "On Passage",
        "date": "2026-12-03",
        "url": "https://clerk.house.gov/evs/2026/roll1.xml",
        "source": "House Clerk",
        "summary": "Passed. yeas 10, nays 1.",
        "identifier": "Roll 1",
        "chamber": "house",
        "documentType": None,
    }
    base.update(overrides)
    return base


def _feed(*items: dict) -> dict:
    return {"updated": AS_OF, "items": list(items)}


def test_stories_count_records_and_skip_trades() -> None:
    policy = dict(POLICY)
    policy["site_name"] = "Example Site"
    records = collect_records(
        _feed(
            _item(),
            _item(
                id="senate-vote-1",
                title="On the Amendment",
                chamber="senate",
                source="Senate.gov",
                url="https://www.senate.gov/legislative/LIS/roll_call_votes/vote1192/vote_119_2_00001.xml",
            ),
            _item(
                id="hr-9-119",
                kind="bill",
                title="Example Act",
                chamber="house",
                source="Congress.gov",
                url="https://www.congress.gov/bill/119th-congress/house-bill/9",
            ),
            _item(
                id="fr-due",
                kind="federal_register",
                title="A proposal",
                source="Federal Register",
                documentType="Proposed Rule",
                summary="Submit comments on or before March 2, 2027.",
                url="https://www.federalregister.gov/documents/2026/12/01/fr-due/example",
            ),
            _item(id="trade-1", kind="trade", title="Not a story", source="House Clerk"),
        ),
        _feed(),
        policy,
    )
    pages = build_story_pages(records, policy, {"fr-due": "2027-03-02"})
    votes = pages["floor-votes.html"]
    assert "1 House roll-call vote" in votes
    assert "1 Senate roll-call vote" in votes
    assert "House Clerk" in votes
    assert "Senate.gov" in votes
    assert f'datetime="{AS_OF}"' in votes
    assert "trade-1" not in votes
    assert "ticker" not in votes
    assert "Example Act" in pages["bills.html"]
    assert "2027-03-02" in pages["deadlines.html"]
    joined = "\n".join(pages.values()).lower()
    for phrase in BANNED:
        assert phrase not in joined
    assert "not a prediction" in joined
