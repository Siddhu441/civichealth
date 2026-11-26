"""Fund utilization calculations against known inputs, and comparability rules."""
from decimal import Decimal

import pandas as pd
import pytest

from app.services.fund_analytics import FundFilters, compute_utilization, fund_regions, fund_summary, pair_allocations
from app.services.ingestion_service import run_sync
from tests.conftest import NHM_CSV


@pytest.mark.parametrize("alloc,spent,unspent,pct,flags", [
    (100, 80, Decimal("20.00"), Decimal("80.00"), []),
    (Decimal("73.3"), Decimal("57.55"), Decimal("15.75"), Decimal("78.51"), []),
    (100, 125, Decimal("-25.00"), Decimal("125.00"), ["over_utilization", "negative_balance"]),
    (0, 5, Decimal("-5.00"), None, ["zero_allocation", "expenditure_without_allocation"]),
    (0, 0, Decimal("0.00"), None, ["zero_allocation"]),
    (None, 5, None, None, ["missing_allocation"]),
    (10, None, None, None, ["missing_expenditure"]),
    (100, -5, Decimal("105.00"), Decimal("-5.00"), ["negative_amount"]),
])
def test_compute_utilization(alloc, spent, unspent, pct, flags):
    u = compute_utilization(alloc, spent)
    assert u.unspent == unspent and u.utilization_pct == pct and u.flags == flags


def _frame(rows):
    cols = ["id", "dataset_id", "dataset_name", "resource_id", "source_url", "region_code", "region_name", "scheme",
            "category", "financial_year", "reporting_period", "is_partial_period", "comparability_group",
            "amount_crore", "source_record_ref"]
    return pd.DataFrame([dict(zip(cols, r)) for r in rows], columns=cols)


def test_pairing_requires_same_group_and_period():
    a = _frame([(1, 1, "A", None, None, "BR", "Bihar", "S", "app", "2022-23", "FY", False, "g1", Decimal(10), "r1"),
                (2, 2, "B", None, None, "BR", "Bihar", "S", "alloc", "2022-23", "FY", False, "g2", Decimal(99), "r2"),
                (3, 1, "A", None, None, "GA", "Goa", "S", "app", "2022-23", "up to Q2", True, "g1", Decimal(5), "r3"),
                (4, 3, "C", None, None, "KL", "Kerala", "S", "app", "2022-23", "FY", False, None, Decimal(5), "r4")])
    e = _frame([(10, 1, "A", None, None, "BR", "Bihar", "S", "exp", "2022-23", "FY", False, "g1", Decimal(8), "e1"),
                (11, 1, "A", None, None, "GA", "Goa", "S", "exp", "2022-23", "FY", False, "g1", Decimal(5), "e2")])
    pairs = pair_allocations(a, e).pairs
    br_g1 = pairs[(pairs.region_code == "BR") & (pairs.comparability_group == "g1")].iloc[0]
    assert float(br_g1.utilization_pct) == 80.0
    br_g2 = pairs[(pairs.region_code == "BR") & (pairs.comparability_group == "g2")].iloc[0]
    assert pd.isna(br_g2.expenditure_id)  # different source family -> not paired
    goa = pairs[pairs.region_code == "GA"]
    assert len(goa) == 2 and goa.utilization_pct.isna().all()  # Q2 allocation vs FY expenditure not paired
    assert "KL" not in set(pairs.region_code)  # no comparability group -> never paired


def test_conflicts_excluded_from_pairs():
    a = _frame([(1, 1, "A", None, None, "BR", "Bihar", "S", "app", "2022-23", "FY", False, "g1", Decimal(10), "r1"),
                (2, 2, "B", None, None, "BR", "Bihar", "S", "app", "2022-23", "FY", False, "g1", Decimal(12), "r2")])
    res = pair_allocations(a, _frame([]))
    assert res.pairs.empty and len(res.conflicts) == 2


def test_summary_from_loaded_data(factory, db, nhm_dataset):
    run_sync(nhm_dataset.id, "upload", factory, file=(NHM_CSV.encode(), "nhm.csv"))
    full = fund_summary(db, FundFilters(include_partial=False))
    assert full["comparable_pairs"] == 8 and full["regions_covered"] == 4
    assert full["matched_allocation_crore"] == pytest.approx(73.30)
    assert full["matched_expenditure_crore"] == pytest.approx(57.55)
    assert full["utilization_pct"] == pytest.approx(78.51)
    assert full["unspent_crore"] == pytest.approx(15.75)
    fy23 = fund_summary(db, FundFilters(financial_year="2022-23"))
    assert fy23["utilization_pct"] == pytest.approx(round(22.5 / 35.1 * 100, 2))
    with_partial = fund_summary(db, FundFilters())
    assert with_partial["comparable_pairs"] == 12
    assert any("partial-year" in n for n in with_partial["notes"])

    rows = {(r["region_code"], r["financial_year"]): r for r in fund_regions(db, FundFilters())}
    an = rows[("AN", "2023-24")]
    assert an["utilization_pct"] is None and "expenditure_without_allocation" in an["flags"]
    assert rows[("BR", "2023-24")]["utilization_pct"] == pytest.approx(125.0)
    assert rows[("BR", "2023-24")]["allocation_resource_id"] == nhm_dataset.resource_id
