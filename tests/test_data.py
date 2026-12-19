from sales_outreach.gate import PATHS


def test_accounts_are_well_formed(accounts):
    assert len(accounts) >= 5
    for acc in accounts.values():
        ids = [s.id for s in acc.sources]
        assert len(ids) == len(set(ids))
        assert all(i.startswith(acc.id + "-S") for i in ids)
        assert acc.expected_verdict in PATHS


def test_every_verdict_is_covered(accounts):
    assert {a.expected_verdict for a in accounts.values()} == set(PATHS)


def test_product_sheet(product):
    assert product.lines and all(k.startswith("P") for k in product.lines)
