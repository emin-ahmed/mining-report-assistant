from mra.catalog import Report, latest_editions, load_reports


def R(id, mine, date, superseded_by=None):
    return Report(id, mine, "Country", "Operator", date, "100%", "https://example.com/x.pdf", 1, "0" * 64,
                  superseded_by=superseded_by)


def test_newest_effective_date_is_the_latest_edition_of_a_mine():
    reports = [R("a-2019", "A", "2019-10-31"), R("a-2024", "A", "2024-12-31"), R("b-2018", "B", "2018-01-01")]
    assert latest_editions(reports) == {"a-2024", "b-2018"}


def test_a_mine_merged_into_another_has_no_latest_edition():
    """Sabodala and Massawa were reported apart before they became Sabodala-Massawa."""
    reports = [R("sabodala-2017", "Sabodala", "2017-08-30", superseded_by="Sabodala-Massawa"),
               R("sabodala-massawa-2025", "Sabodala-Massawa", "2025-12-31")]
    assert latest_editions(reports) == {"sabodala-massawa-2025"}


def test_the_real_catalogue_is_consistent():
    reports = load_reports()
    assert len({r.id for r in reports}) == len({r.sha256 for r in reports}) == len(reports) == 39
    mines = {r.mine for r in reports}
    assert all(r.superseded_by in mines for r in reports if r.superseded_by)
    assert all(r.id.split("-20")[-1][:2] == r.effective_date[2:4] for r in reports)  # id carries the effective year
    for mine in mines:  # one mine, one country
        assert len({r.country for r in reports if r.mine == mine}) == 1
