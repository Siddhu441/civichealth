"""Column, financial-year, number and geographic normalization."""
from decimal import Decimal

import pandas as pd
import pytest

from app.etl.transform import transform
from app.utils.parsing import normalize_column, parse_financial_year, parse_number, parse_period, to_crore
from app.utils.regions import is_group_row, resolve_region


@pytest.mark.parametrize("raw,expected", [
    ("2022-23 - App", "2022_23_app"),
    ("_2022_23___app", "2022_23_app"),
    ("2024-25 (up to Q2) - Exp", "2024_25_up_to_q2_exp"),
    ("Institutional Delivery (%) - ST", "institutional_delivery_pct_st"),
    ("State/UT", "state_ut"),
])
def test_normalize_column(raw, expected):
    assert normalize_column(raw) == expected


@pytest.mark.parametrize("raw,expected", [
    ("2022-23", "2022-23"), ("2022_23_app", "2022-23"), ("FY 2022-2023", "2022-23"), ("1999-00", "1999-00"),
    ("2024-25 (up to Q2)", "2024-25"), ("2022-24", None), ("2023", None), (None, None),
])
def test_parse_financial_year(raw, expected):
    assert parse_financial_year(raw) == expected


def test_parse_period():
    assert parse_period("2024_25_up_to_q2_app") == ("up to Q2", True)
    assert parse_period("2023-24 - App") == ("FY", False)
    assert parse_period("2023-24 up to Q4") == ("up to Q4", False)


@pytest.mark.parametrize("raw,value,warns", [
    ("1,23,456.50", Decimal("123456.50"), False), ("-", None, False), ("NA", None, False), ("", None, False),
    ("(12.5)", Decimal("-12.5"), False), ("45*", Decimal("45"), True), (12, Decimal("12"), False),
    (float("nan"), None, False),
])
def test_parse_number(raw, value, warns):
    v, w = parse_number(raw)
    assert v == value and bool(w) == warns


def test_parse_number_invalid():
    v, w = parse_number("twelve")
    assert v is None and w.startswith("not a number")


def test_unit_conversion():
    assert to_crore(Decimal("150"), "lakh") == Decimal("1.5000")
    assert to_crore(None, "lakh") is None
    with pytest.raises(ValueError):
        to_crore(Decimal(1), "furlongs")


@pytest.mark.parametrize("raw,code", [
    ("Orissa", "OD"), ("ODISHA", "OD"), ("A & N Islands", "AN"), ("Andaman & Nicobar Islands", "AN"),
    ("Jammu & Kashmir", "JK"), ("J&K", "JK"), ("Delhi (NCT)", "DL"), ("NCT of Delhi", "DL"),
    ("Pondicherry", "PY"), ("Dadra & Nagar Haveli and Daman & Diu", "DH"), ("Daman & Diu", "DD"),
    ("Total", "IN"), ("All India", "IN"), ("Bihar*", "BR"), ("  tamil nadu ", "TN"), ("Telengana", "TS"),
    ("Pudducherry", "PY"), ("Andaman and Nicobar Isalnds", "AN"),  # typos in live data.gov.in resources
])
def test_resolve_region(raw, code):
    assert resolve_region(raw).code == code


@pytest.mark.parametrize("raw", ["Atlantis", "", None, "Bihar and Jharkhand"])
def test_unknown_regions_not_guessed(raw):
    assert resolve_region(raw) is None


def test_group_rows():
    assert is_group_row("Non-High Focus States") and is_group_row("NE States") and not is_group_row("Bihar")


def test_wide_profile_transform_and_rejections():
    df = pd.DataFrame({
        "Sl. No.": ["1", "2", "3", "4", "5"],
        "State/UT": ["Bihar", "Atlantis", "High Focus States", "Kerala", "Goa"],
        "2022-23 - App": ["100", "5", "9", "abc", ""],
        "2022-23 - Exp": ["50", "5", "9", "10", "-"],
    })
    out = transform(df, "fy_allocation_expenditure_wide", {"unit": "lakh", "scheme": "S"})
    by = {(r.region.code, r.target): r.values for r in out.records}
    assert by[("BR", "budget")]["amount_crore"] == Decimal("1.0000")
    assert by[("BR", "expenditure")]["amount_crore"] == Decimal("0.5000")
    # Missing values stay missing (never zero-filled)
    assert by[("GA", "budget")]["amount_crore"] is None
    assert out.skipped == 1  # group row
    reasons = [r.reason for r in out.rejected]
    assert any("unrecognized region 'Atlantis'" in r for r in reasons)
    assert any("not a number" in r for r in reasons)
    assert ("KL", "expenditure") in by and ("KL", "budget") not in by


def test_conflicting_duplicates_all_rejected_exact_duplicates_skipped():
    df = pd.DataFrame({"State/UT": ["Bihar", "Bihar", "Goa", "Goa"],
                       "2022-23 - App": ["1", "2", "3", "3"]})
    out = transform(df, "fy_allocation_expenditure_wide", {"unit": "crore", "scheme": "S"})
    assert [r.region.code for r in out.records] == ["GA"]
    assert out.skipped == 1
    assert sum("conflicting duplicate" in r.reason for r in out.rejected) == 2


def test_totals_check_handles_per_state_reference_periods():
    """NHP-style tables: each State has its own reference date and the total row has none."""
    df = pd.DataFrame({"State/UT/Division": ["Bihar", "Kerala", "All India"],
                       "Total Hospital (Government ) - Number": ["10", "5", "15"],
                       "Reference Period": ["31.12.2019", "31.03.2020", "NA"]})
    opts = {"period_column": "Reference Period",
            "columns": [{"match": ["total_hospital", "number"], "facility_type": "Government hospital"}]}
    from app.etl.validators import validate_output
    ok = transform(df, "facility_counts", opts)
    validate_output(ok, None, 3)
    assert not any("differs from source total" in w for w in ok.warnings)
    bad = transform(df.replace({"15": "99"}), "facility_counts", opts)
    validate_output(bad, None, 3)
    assert any("differs from source total" in w for w in bad.warnings)


def test_facility_directory_maps_nin_columns():
    df = pd.DataFrame({"SrNo": ["1"], "Health Facility Name": ["PHC Rampur"], "Facility Type": ["PHC"],
                       "State_Name": ["Bihar"], "District_Name": ["Patna"], "pincode": ["800001"],
                       "latitude": ["25.6"], "longitude": ["85.1"]})
    out = transform(df, "facility_directory", {})
    assert len(out.records) == 1 and out.records[0].values["name"] == "PHC Rampur"
    assert out.records[0].values["district"] == "Patna" and out.records[0].region.code == "BR"
