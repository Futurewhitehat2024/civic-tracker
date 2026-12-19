from scrapers.geo import normalize_jurisdiction


def test_jurisdiction_normalizes_state_and_county() -> None:
    assert normalize_jurisdiction({"level": "county", "state": "fl", "countyFips": "12021"}) == {
        "level": "county",
        "state": "FL",
        "countyFips": "12021",
    }
    assert normalize_jurisdiction({"level": "federal", "state": "FL", "countyFips": "12021"}) == {
        "level": "federal",
        "state": None,
        "countyFips": None,
    }
