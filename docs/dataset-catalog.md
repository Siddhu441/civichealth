# Dataset catalog

Seeded by `python -m app.db.init_db` from `backend/app/services/dataset_catalog.py`. All details below were read
from each resource's public data.gov.in page on **2026-10-25**. Licence: Government Open Data License – India.
API: every resource was confirmed with a real key on 2026-10-25; datasets 1-6 are synced (681 records).
Dataset 7 is reachable but not yet synced (192,905 rows).

| # | Dataset | Category | Resource ID |
|---|---|---|---|
| 1 | NHM Nutrition Programmes: approvals vs expenditure 2022-23 to 2024-25 | budget + expenditure | `fc770332-1bce-41c1-866e-8236b3830fe4` |
| 2 | NHM Central Allocation 2021-22 | budget | `3450b93a-339a-41da-b38d-3705244a5af0` |
| 3 | RHS 2021-22: PHCs, SHCs and District Hospitals | facilities | `f1cd67be-1623-4e43-8410-d71bea7ba11d` |
| 4 | NHP 2021: Government hospitals and beds (rural/urban) | facilities | `4f596700-90bc-4940-9487-b0ad5e63f06a` |
| 5 | Full Immunization Coverage 2023-24 | health indicator | `808b9b9c-8720-4fe8-8d52-7de613f2c5a3` |
| 6 | IMR, institutional delivery, underweight children (reply of 07-12-2022) | health indicator | `097021b9-5ef5-4d9e-814a-c5dd240d8400` |
| 7 | NIN Health Facilities with Geo Code | facilities (directory) | `0dfebd78-bac4-44be-9291-025a983323f4` |

---

### 1. State/UT-wise funds released and utilized for Nutrition Programmes under NHM, 2022-23 to 2024-25
- **Publisher:** Rajya Sabha (RS Session 266, Starred Q. 249, answered 18 Dec 2024); data from MoHFW
- **Source:** https://www.data.gov.in/resource/stateut-wise-funds-released-and-utilized-nutrition-programmes-under-national-health
- **Fields:** Sl. No., State/UT, 2022-23 - App, 2022-23 - Exp, 2023-24 - App, 2023-24 - Exp, 2024-25 (up to Q2) - App, 2024-25 (up to Q2) - Exp
- **Granularity / period:** State/UT · FY 2022-23, 2023-24, 2024-25 (up to Q2) · **Portal frequency label:** Quarterly (published 31 Dec 2024)
- **Format:** CSV; JSON via API · **Profile:** `fy_allocation_expenditure_wide`, unit lakh, group `nhm-nutrition-spip-fmr`
- **Limitations:** INR lakh. "App" = SPIP approvals, "Exp" = expenditure per Financial Management Reports (provisional).
  Expenditure includes State share and opening unspent balances, so > 100 % utilization can be legitimate.
  2024-25 expenditure is partial (to 30 Sep 2024 for most States; earlier for some). Title says "released" but the
  columns are approvals.

### 2. State/UT-wise Central Allocation under NHM during 2021-22
- **Publisher:** Rajya Sabha (Session 254, Unstarred Q. 265); MoHFW
- **Source:** https://data.gov.in/resource/stateut-wise-central-allocation-under-nhm-during-2021-22
- **Fields:** Sl. No., State/UT, Central Allocation (Rs. in crore)
- **Granularity / period:** State/UT · FY 2021-22 · published 30 Mar 2022
- **Profile:** `single_value_amount`, unit crore, group `nhm-central-allocation`
- **Limitations:** central share only; no expenditure on the same basis is catalogued, so no utilization is computed.

### 3. Total Number of PHCs, SHCs and District Hospitals as per RHS 2021-22
- **Publisher:** Rajya Sabha (Session 265, Unstarred Q. 1714); MoHFW Rural Health Statistics
- **Source:** https://www.data.gov.in/resource/stateut-wise-total-number-primary-health-centres-phcs-sub-health-centres-shcs-and-district
- **Fields:** State/UT, Sub-Health Centres (SHCs), Primary Health Centres (PHCs), District Hospitals
- **Granularity / period:** State/UT · RHS 2021-22 (as on 31 Mar 2022) · published 23 Oct 2024
- **Profile:** `facility_counts`
- **Limitations:** counts only (no locations/services); CHCs not included.

### 4. Government Hospitals and Beds in Rural and Urban Areas (Provisional), NHP 2021
- **Publisher:** Rajya Sabha (Session 259, Unstarred Q. 595); National Health Profile 2021
- **Source:** https://ap.data.gov.in/resource/stateut-wise-number-government-hospitals-and-beds-rural-and-urban-areas-india-provisional
- **Fields:** Sl. No, State/UT/Division, Rural/Urban/Total Hospital (Government) - Number and - Beds, Reference Period
- **Granularity / period:** State/UT · reference period varies by State (column) · published 29 Nov 2023
- **Profile:** `facility_counts` with per-row `Reference Period`
- **Limitations:** provisional; includes central, state and local-body hospitals; some States count PHCs as hospitals;
  overlaps with RHS - never add the two datasets together.

### 5. Percentage of Full Immunization Coverage (FIC) during 2023-24
- **Publisher:** Rajya Sabha (Session 265, Unstarred Q. 1709); HMIS
- **Source:** https://data.gov.in/resource/stateut-wise-details-percentage-full-immunization-coverage-fic-during-2023-24
- **Fields:** State/UT, 2023-24 · **Period:** FY 2023-24 · published 23 Oct 2024
- **Profile:** `indicator_columns` (code `FIC`, unit %)
- **Limitations:** HMIS coverage against estimated targets; values above 100 % occur and are kept as reported.

### 6. Infant Mortality Rate, Institutional Delivery and Underweight Children under 5 (reply of 07 Dec 2022)
- **Publisher:** Rajya Sabha (Session 258, Unstarred Q. 142); MoHFW
- **Source:** https://www.data.gov.in/resource/state-wise-details-infant-mortality-rate-institutional-delivery-and-prevalence-under
- **Fields:** S.No., States/ Indicators, IMR - ST / All, Institutional Delivery (%) - ST / All, Underweight children < 5 (%) - ST / All
- **Granularity:** State · published 19 May 2023
- **Profile:** `indicator_columns` (codes `IMR`, `INST_DELIVERY`, `UNDERWEIGHT_U5`; groups All / Scheduled Tribes)
- **Limitations:** the portal metadata does not state the survey round or reference year - stored as
  "As reported 07-12-2022"; check the original answer before comparing with other periods.

### 7. NIN Health Facilities with Geo Code and additional parameters
- **Publisher:** MoHFW / National Institute of Health and Family Welfare (NIHFW)
- **Source:** https://data.gov.in/resource/nin-health-faclities-geo-code-and-additional-parameters-updated-till-last-month
- **Fields:** not published in portal metadata · **Frequency label:** Monthly (page last updated 10 Dec 2021)
- **Profile:** `facility_directory` (matches common column names)
- **Limitations:** the portal points to an external web service (info.nhp.gov.in), so the resource API may return
  no records. **Disabled for scheduled sync** until a first manual sync confirms the layout.

## Categories still to be covered

Searches on 2026-10-25 found no data.gov.in *resource* for: multi-year NHM central release vs expenditure
(available as PDF annexures at nhsrcindia.org / sansad.in), State-wise PM-JAY releases with a matching allocation
(the scheme has no State-specific allocation), CHC counts, and recent State-wise MMR. They can be added through
`scripts/discover_datasets.py` when a resource is published, or imported from portal downloads.
