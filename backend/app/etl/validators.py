"""Dataset-level validation: record counts, aggregate totals vs source 'Total' rows, rejection ratios."""
from __future__ import annotations

from collections import defaultdict
from decimal import Decimal

from app.etl.transform import TransformOutput
from app.utils.regions import NATIONAL_CODE

TOTAL_TOLERANCE = Decimal("0.01")  # 1% difference between sum of States/UTs and the source's own total row
COUNT_DROP_WARNING = 0.5  # warn if a refresh returns < 50% of the previous successful record count


class ValidationFailure(Exception):
    """The fetched data as a whole is unusable; nothing will be loaded and the last good version is kept."""


def validate_extracted_rows(row_count: int, total_reported: int | None) -> None:
    if row_count == 0:
        raise ValidationFailure("Source returned no rows; keeping the previously loaded version")
    if total_reported is not None and row_count < total_reported:
        raise ValidationFailure(f"Only {row_count} of {total_reported} reported rows were received")


def validate_output(output: TransformOutput, previous_fetched: int | None, fetched: int) -> None:
    if not output.records:
        reasons = "; ".join(sorted({r.reason for r in output.rejected})[:5]) or "no recognisable rows"
        raise ValidationFailure(f"No valid records after validation ({reasons})")

    if previous_fetched and fetched < previous_fetched * COUNT_DROP_WARNING:
        output.warn(f"Row count dropped from {previous_fetched} to {fetched} since the last successful sync")

    if len(output.rejected) > len(output.records):
        output.warn(f"More rejected ({len(output.rejected)}) than accepted ({len(output.records)}) records; "
                    "check the transform profile against the source columns")

    _check_totals(output)


def _check_totals(output: TransformOutput) -> None:
    """Compare the sum of States/UTs with the national total row, where the source provides one."""
    amount_field = {"budget": "amount_crore", "expenditure": "amount_crore", "facility_stat": "value"}
    sums: dict[tuple, Decimal] = defaultdict(Decimal)
    # Same key without reporting_period: sources such as NHP give each State its own reference date,
    # while the total row has none - those must still be compared.
    sums_any_period: dict[tuple, Decimal] = defaultdict(Decimal)
    totals: dict[tuple, tuple[Decimal, tuple]] = {}
    for rec in output.records:
        field = amount_field.get(rec.target)
        if not field:
            continue
        value = rec.values.get(field)
        if value is None:
            continue
        key = (rec.target, *[rec.values.get(k) for k in rec.key_fields])
        key_any = (rec.target, *[rec.values.get(k) for k in rec.key_fields if k != "reporting_period"])
        if rec.region.code == NATIONAL_CODE:
            totals[key] = (value, key_any)
        else:
            sums[key] += value
            sums_any_period[key_any] += value
    for key, (total, key_any) in totals.items():
        s = sums[key] if key in sums else sums_any_period.get(key_any, Decimal(0))
        if total and abs(s - total) / abs(total) > TOTAL_TOLERANCE:
            output.warn(f"Sum of States/UTs ({s}) differs from source total ({total}) for "
                        f"{' / '.join(str(k) for k in key)} by more than {TOTAL_TOLERANCE * 100}%")
