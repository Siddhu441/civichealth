"""Verified data.gov.in resources registered by init_db.

Every resource ID, title, column list and note below was read from the resource's public page on
data.gov.in (embedded portal metadata) on 2026-10-25. `api_status` starts as "unverified": the portal
metadata flags an API (`field_is_api_available=1`) but a real call needs your DATA_GOV_IN_API_KEY.
The first successful API sync flips it to "yes". See docs/dataset-catalog.md.
"""
from __future__ import annotations

WEEKLY = 7 * 24 * 60
RS_REFERENCE = "Rajya Sabha answer; data from Ministry of Health and Family Welfare (MoHFW)"

VERIFIED_CATALOG: list[dict] = [
    {
        "slug": "nhm-nutrition-approval-expenditure-2022-25",
        "resource_id": "fc770332-1bce-41c1-866e-8236b3830fe4",
        "name": "State/UT-wise funds released and utilized for Nutrition Programmes under National Health Mission "
                "(NHM) from 2022-23 to 2024-25",
        "publisher": RS_REFERENCE + " (RS Session 266, Starred Q. 249, 18 Dec 2024)",
        "source_url": "https://www.data.gov.in/resource/stateut-wise-funds-released-and-utilized-nutrition-programmes-under-national-health",
        "category": "budget_expenditure",
        "profile": "fy_allocation_expenditure_wide",
        "profile_options": {
            "unit": "lakh",
            "scheme": "NHM - Nutrition Programmes",
            "allocation_category": "SPIP approval",
            "expenditure_category": "Expenditure (FMR, provisional)",
        },
        "comparability_group": "nhm-nutrition-spip-fmr",
        "available_fields": ["Sl. No.", "State/UT", "2022-23 - App", "2022-23 - Exp", "2023-24 - App",
                             "2023-24 - Exp", "2024-25 (up to Q2) - App", "2024-25 (up to Q2) - Exp"],
        "geographic_granularity": "State/UT",
        "reporting_period": "FY 2022-23, 2023-24 and 2024-25 (2024-25 up to Q2)",
        "update_frequency": "Portal label: Quarterly (published once, 31 Dec 2024)",
        "data_format": "CSV (portal download); JSON via resource API",
        "known_limitations": (
            "Amounts in INR lakh (normalized to crore). SPIP approval and expenditure are as per Financial "
            "Management Reports submitted by States/UTs and are provisional. Expenditure includes expenditure "
            "against central release, corresponding State share and unspent balances at the beginning of the year, "
            "so utilization above 100% can be legitimate. 2024-25 expenditure is only up to 30.09.2024 for most "
            "States (earlier for AR, PB, KN, MZ, MG) - partial period, not comparable with full years."
        ),
        "refresh_interval_minutes": WEEKLY,
    },
    {
        "slug": "nhm-central-allocation-2021-22",
        "resource_id": "3450b93a-339a-41da-b38d-3705244a5af0",
        "name": "State/UT- wise Central Allocation under NHM during 2021-22",
        "publisher": RS_REFERENCE + " (RS Session 254, Unstarred Q. 265)",
        "source_url": "https://data.gov.in/resource/stateut-wise-central-allocation-under-nhm-during-2021-22",
        "category": "budget",
        "profile": "single_value_amount",
        "profile_options": {
            "target": "budget",
            "value_column": {"match": ["central_allocation"]},
            "financial_year": "2021-22",
            "unit": "crore",
            "scheme": "National Health Mission (NHM)",
            "category": "Central allocation",
        },
        "comparability_group": "nhm-central-allocation",
        "available_fields": ["Sl. No.", "State/UT", "Central Allocation (Rs. in crore)"],
        "geographic_granularity": "State/UT",
        "reporting_period": "FY 2021-22",
        "update_frequency": "Portal label: Quarterly (published once, 30 Mar 2022)",
        "data_format": "CSV (portal download); JSON via resource API",
        "known_limitations": (
            "Central allocation only (excludes State share). No expenditure on the same basis is available in this "
            "catalog, so utilization is not computed for this dataset. Single financial year."
        ),
        "refresh_interval_minutes": WEEKLY,
    },
    {
        "slug": "rhs-2021-22-phc-shc-district-hospitals",
        "resource_id": "f1cd67be-1623-4e43-8410-d71bea7ba11d",
        "name": "State/UT-wise Total Number of Primary Health Centres (PHCs), Sub-Health Centres (SHCs) and District "
                "Hospitals in the Country as per Rural Health Statistics (RHS) during 2021-22",
        "publisher": RS_REFERENCE + " (RS Session 265, Unstarred Q. 1714)",
        "source_url": "https://www.data.gov.in/resource/stateut-wise-total-number-primary-health-centres-phcs-sub-health-centres-shcs-and-district",
        "category": "facilities",
        "profile": "facility_counts",
        "profile_options": {
            "reporting_period": "RHS 2021-22 (as on 31 March 2022)",
            "columns": [
                {"match": ["sub_health_centres"], "facility_type": "Sub-Health Centre (SHC)", "metric": "count"},
                {"match": ["primary_health_centres"], "facility_type": "Primary Health Centre (PHC)", "metric": "count"},
                {"match": ["district_hospitals"], "facility_type": "District Hospital", "metric": "count"},
            ],
        },
        "comparability_group": None,
        "available_fields": ["State/UT", "Sub-Health Centres (SHCs)", "Primary Health Centres (PHCs)",
                             "District Hospitals"],
        "geographic_granularity": "State/UT",
        "reporting_period": "RHS 2021-22",
        "update_frequency": "Portal label: Quarterly (published 23 Oct 2024)",
        "data_format": "CSV (portal download); JSON via resource API",
        "known_limitations": "Counts only (no individual facility details, services or locations). "
                             "CHCs are not included in this table.",
        "refresh_interval_minutes": WEEKLY,
    },
    {
        "slug": "nhp-2021-government-hospitals-beds",
        "resource_id": "4f596700-90bc-4940-9487-b0ad5e63f06a",
        "name": "State/UT-wise Number of Government Hospitals and Beds in Rural and Urban Areas in India (Provisional) "
                "as per the Information Published in National Health Profile (NHP) 2021",
        "publisher": RS_REFERENCE + " (RS Session 259, Unstarred Q. 595)",
        "source_url": "https://ap.data.gov.in/resource/stateut-wise-number-government-hospitals-and-beds-rural-and-urban-areas-india-provisional",
        "category": "facilities",
        "profile": "facility_counts",
        "profile_options": {
            "period_column": "Reference Period",
            "reporting_period": "NHP 2021",
            "columns": [
                {"match": ["rural", "number"], "facility_type": "Government hospital", "metric": "count", "area": "rural"},
                {"match": ["rural", "beds"], "facility_type": "Government hospital", "metric": "beds", "area": "rural"},
                {"match": ["urban", "number"], "facility_type": "Government hospital", "metric": "count", "area": "urban"},
                {"match": ["urban", "beds"], "facility_type": "Government hospital", "metric": "beds", "area": "urban"},
                {"match": ["total_hospital", "number"], "facility_type": "Government hospital", "metric": "count", "area": "total"},
                {"match": ["total_hospital", "beds"], "facility_type": "Government hospital", "metric": "beds", "area": "total"},
            ],
        },
        "comparability_group": None,
        "available_fields": ["Sl. No", "State/UT/Division", "Rural Hosital (Government ) - Number",
                             "Rural Hosital (Government ) - Beds", "Urban Hospitals (Government ) - Number",
                             "Urban Hospitals (Government ) - Beds", "Total Hospital (Government ) - Number",
                             "Total Hospital (Government ) - Beds", "Reference Period"],
        "geographic_granularity": "State/UT",
        "reporting_period": "NHP 2021 (reference period varies by State - see 'Reference Period' column)",
        "update_frequency": "Portal label: Quarterly (published 29 Nov 2023)",
        "data_format": "CSV (portal download); JSON via resource API",
        "known_limitations": (
            "Provisional. Government hospitals include central, state and local-body hospitals; some States "
            "include PHCs in the hospital count, and reference years differ between States, so cross-State "
            "comparisons need care. Do not add these counts to RHS facility counts (overlap)."
        ),
        "refresh_interval_minutes": WEEKLY,
    },
    {
        "slug": "fic-2023-24",
        "resource_id": "808b9b9c-8720-4fe8-8d52-7de613f2c5a3",
        "name": "State/UT-wise Details of Percentage of Full Immunization Coverage (FIC) during 2023-24",
        "publisher": RS_REFERENCE + " (RS Session 265, Unstarred Q. 1709; source HMIS)",
        "source_url": "https://data.gov.in/resource/stateut-wise-details-percentage-full-immunization-coverage-fic-during-2023-24",
        "category": "health_indicator",
        "profile": "indicator_columns",
        "profile_options": {
            "indicators": [
                {"match": ["2023_24"], "code": "FIC", "name": "Full Immunization Coverage", "unit": "%",
                 "population_group": "All", "reporting_period": "2023-24"},
            ],
        },
        "comparability_group": None,
        "available_fields": ["State/UT", "2023-24"],
        "geographic_granularity": "State/UT",
        "reporting_period": "FY 2023-24",
        "update_frequency": "Portal label: Quarterly (published 23 Oct 2024)",
        "data_format": "CSV (portal download); JSON via resource API",
        "known_limitations": "HMIS-reported coverage against estimated target population; values above 100% occur "
                             "when the estimated denominator is too low and are kept as reported.",
        "refresh_interval_minutes": WEEKLY,
    },
    {
        "slug": "imr-institutional-delivery-underweight-2022",
        "resource_id": "097021b9-5ef5-4d9e-814a-c5dd240d8400",
        "name": "State-wise Details of the Infant Mortality Rate, Institutional Delivery and Prevalence of Under Weight "
                "Children under five years of Age (in Reply to Unstarred Question on 07 December, 2022)",
        "publisher": RS_REFERENCE + " (RS Session 258, Unstarred Q. 142)",
        "source_url": "https://www.data.gov.in/resource/state-wise-details-infant-mortality-rate-institutional-delivery-and-prevalence-under",
        "category": "health_indicator",
        "profile": "indicator_columns",
        "profile_options": {
            "region_column": "States/ Indicators",
            "indicators": [
                {"match": ["infant_mortality_rate"], "endswith": "_st", "code": "IMR", "name": "Infant Mortality Rate",
                 "unit": "per 1,000 live births", "population_group": "Scheduled Tribes",
                 "reporting_period": "As reported 07-12-2022"},
                {"match": ["infant_mortality_rate"], "endswith": "_all", "code": "IMR", "name": "Infant Mortality Rate",
                 "unit": "per 1,000 live births", "population_group": "All",
                 "reporting_period": "As reported 07-12-2022"},
                {"match": ["institutional_delivery"], "endswith": "_st", "code": "INST_DELIVERY",
                 "name": "Institutional deliveries", "unit": "%", "population_group": "Scheduled Tribes",
                 "reporting_period": "As reported 07-12-2022"},
                {"match": ["institutional_delivery"], "endswith": "_all", "code": "INST_DELIVERY",
                 "name": "Institutional deliveries", "unit": "%", "population_group": "All",
                 "reporting_period": "As reported 07-12-2022"},
                {"match": ["under_weight"], "endswith": "_st", "code": "UNDERWEIGHT_U5",
                 "name": "Underweight children under 5 (weight-for-age)", "unit": "%",
                 "population_group": "Scheduled Tribes", "reporting_period": "As reported 07-12-2022"},
                {"match": ["under_weight"], "endswith": "_all", "code": "UNDERWEIGHT_U5",
                 "name": "Underweight children under 5 (weight-for-age)", "unit": "%",
                 "population_group": "All", "reporting_period": "As reported 07-12-2022"},
            ],
        },
        "comparability_group": None,
        "available_fields": ["S.No.", "States/ Indicators", "Infant Mortality Rate - ST", "Infant Mortality Rate - All",
                             "Institutional Delivery (%) - ST", "Institutional Delivery (%) - All",
                             "Prevalence of Under Weight Children under (5) Years of Age (%) (Weight for Age) - ST",
                             "Prevalence of Under Weight Children under (5) Years of Age (%) (Weight for Age) - All"],
        "geographic_granularity": "State",
        "reporting_period": "As reported in the Rajya Sabha reply of 07 Dec 2022",
        "update_frequency": "Portal label: Quarterly (published 19 May 2023)",
        "data_format": "CSV (portal download); JSON via resource API",
        "known_limitations": (
            "The portal metadata does not state the underlying survey round or reference year; check the original "
            "parliamentary answer before comparing with other periods. ST = Scheduled Tribes."
        ),
        "refresh_interval_minutes": WEEKLY,
    },
    {
        "slug": "nin-health-facilities-geocoded",
        "resource_id": "0dfebd78-bac4-44be-9291-025a983323f4",
        "name": "NIN Health Facilities with Geo Code and additional parameters (updated till last month)",
        "publisher": "Ministry of Health and Family Welfare / National Institute of Health and Family Welfare (NIHFW)",
        "source_url": "https://data.gov.in/resource/nin-health-faclities-geo-code-and-additional-parameters-updated-till-last-month",
        "category": "facilities",
        "profile": "facility_directory",
        "profile_options": {},
        "comparability_group": None,
        "available_fields": [],
        "geographic_granularity": "Facility (point location)",
        "reporting_period": "Rolling (portal: updated till last month; page last updated 10 Dec 2021)",
        "update_frequency": "Portal label: Monthly",
        "data_format": "Portal points to an external web service (info.nhp.gov.in CSV)",
        "known_limitations": (
            "Column names are not published in the portal metadata, so the facility_directory profile matches "
            "common column names; verify with a first sync before relying on it. The portal references an external "
            "web service, so the data.gov.in resource API may not return records. Disabled for scheduled sync "
            "until verified."
        ),
        "is_enabled": False,
        "refresh_interval_minutes": None,
    },
]
