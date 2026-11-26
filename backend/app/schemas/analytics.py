from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel


class FundYearRow(BaseModel):
    comparability_group: str | None
    scheme: str
    financial_year: str
    reporting_period: str
    allocated_crore: float
    spent_crore: float
    unspent_crore: float | None
    utilization_pct: float | None
    regions: int
    pairs: int
    is_partial_period: bool


class CategoryTotal(BaseModel):
    category: str
    scheme: str
    financial_year: str
    reporting_period: str
    amount_crore: float | None
    records: int
    missing_values: int


class FundSummary(BaseModel):
    matched_allocation_crore: float | None
    matched_expenditure_crore: float | None
    unspent_crore: float | None
    utilization_pct: float | None
    reported_allocation_records: int
    reported_expenditure_records: int
    reported_allocation_crore_by_category: list[CategoryTotal]
    reported_expenditure_crore_by_category: list[CategoryTotal]
    comparable_pairs: int
    unpaired_records: int
    conflicting_records: int
    regions_covered: int
    financial_years: list[str]
    schemes: list[str]
    comparability_groups: list[str]
    by_year: list[FundYearRow]
    notes: list[str]


class FundRegionRow(BaseModel):
    comparability_group: str | None
    region_code: str
    region_name: str | None
    scheme: str
    financial_year: str
    reporting_period: str
    is_partial_period: bool
    allocation_id: int | None = None
    allocation_category: str | None = None
    allocated_crore: float | None = None
    allocation_dataset: str | None = None
    allocation_resource_id: str | None = None
    allocation_source_url: str | None = None
    allocation_source_ref: str | None = None
    expenditure_id: int | None = None
    expenditure_category: str | None = None
    spent_crore: float | None = None
    expenditure_dataset: str | None = None
    expenditure_resource_id: str | None = None
    expenditure_source_url: str | None = None
    expenditure_source_ref: str | None = None
    unspent_crore: float | None = None
    utilization_pct: float | None = None
    flags: list[str] = []


class LatestSync(BaseModel):
    dataset_name: str
    at: datetime


class DashboardSummary(BaseModel):
    financial_year: str | None
    total_allocation_crore: float | None
    total_expenditure_crore: float | None
    unspent_crore: float | None
    utilization_pct: float | None
    comparable_pairs: int
    fund_notes: list[str]
    fund_by_year: list[FundYearRow]
    regions_covered: int
    facilities: dict[str, Any]
    active_alerts: int
    active_alerts_by_severity: dict[str, int]
    latest_sync: LatestSync | None
    datasets_total: int
    datasets_synced: int
    api_key_configured: bool
    contains_sample_data: bool


class IndicatorInfo(BaseModel):
    indicator_code: str
    indicator_name: str
    unit: str
    population_group: str
    reporting_period: str
    dataset_id: int
    dataset_name: str
    source_url: str | None
    limitations: str | None
    regions_total: int
    regions_with_value: int
    regions_missing: int


class IndicatorValue(BaseModel):
    id: int
    region_code: str
    region_name: str
    region_type: str
    indicator_code: str
    indicator_name: str
    population_group: str
    reporting_period: str
    value: float | None
    unit: str
    dataset_id: int
    dataset_name: str
    source_url: str | None
    source_record_ref: str | None


class ComparisonPoint(BaseModel):
    region_code: str
    region_name: str
    x: float
    y: float
    scheme: str | None
    comparability_group: str | None


class SpendingComparison(BaseModel):
    indicator_code: str
    population_group: str
    financial_year: str
    measure: str
    points: list[ComparisonPoint]
    n: int
    pearson_r: float | None
    indicator_periods: list[str]
    regions_missing_fund_data: list[str]
    regions_missing_indicator: list[str]
    caveats: list[str]


class FacilityStatOut(BaseModel):
    id: int
    region_code: str
    region_name: str
    facility_type: str
    metric: str
    area: str
    reporting_period: str
    value: float | None
    dataset_id: int
    dataset_name: str
    source_url: str | None
    source_record_ref: str | None


class FacilitySummaryRow(BaseModel):
    dataset_id: int
    dataset_name: str
    facility_type: str
    metric: str
    area: str
    reporting_period: str
    total: float | None
    regions: int
    regions_missing_value: int


class FacilityOut(BaseModel):
    id: int
    facility_code: str | None
    name: str
    facility_type: str | None
    ownership: str | None
    region_code: str
    region_name: str
    district: str | None
    address: str | None
    pincode: str | None
    latitude: float | None
    longitude: float | None
    services: list[str]
    dataset_name: str
    source_url: str | None
    source_record_ref: str | None


class RegionOut(BaseModel):
    code: str
    name: str
    region_type: str
