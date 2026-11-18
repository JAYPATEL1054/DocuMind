
import re
from decimal import Decimal, InvalidOperation

MONEY_UNITS = {"crore", "lakh", "thousand", "million", "billion"}
REPORTING_BASES = {"standalone", "consolidated"}


def income_section_total_evidence(page):
    """Find a unique Total row within an explicit income statement."""
    from financial_evidence import (
        extract_metric_rows,
        financial_section_basis,
    )

    headings = [
        " ".join(line.split()).casefold()
        for line in page.get_text(
            "text", sort=True
        ).splitlines()[:15]
    ]

    if not any(
        heading in (
            "standalone profit and loss account",
            "consolidated profit and loss account",
        )
        for heading in headings
    ):
        return None

    if financial_section_basis(page) not in (
        "standalone", "consolidated"
    ):
        return None

    words = page.get_text("words")
    limit = page.rect.width / 3

    income = sorted(
        w[1] for w in words
        if w[4].upper().strip(":") == "INCOME"
        and w[0] < limit
    )

    expenditure = sorted(
        w[1] for w in words
        if w[4].upper().strip(":") == "EXPENDITURE"
        and w[0] < limit
    )

    if not income:
        return None

    following = [
        y for y in expenditure
        if y > income[0]
    ]

    if not following:
        return None

    rows = [
        row for row in extract_metric_rows(page, "total")
        if income[0] < row["row_y"] < following[0]
    ]

    return rows[0] if len(rows) == 1 else None


def inspect_financial_record(record):
    issues = []
    metric = str(record.get("metric") or "")
    source = str(record.get("source_text") or "")
    raw = str(record.get("original_value") or "")
    amount = record.get("amount")

    literal_metric = bool(
        metric and re.search(
            r"\s+".join(re.escape(w) for w in metric.split()),
            source,
            re.IGNORECASE,
        )
    )

    contextual_metric = (
        record.get("metric_context") == "income_section_total"
        and metric.strip().casefold() == "total income"
        and bool(re.match(r"^total\s+", source, re.IGNORECASE))
    )

    if not (literal_metric or contextual_metric):
        issues.append("Metric not found in source row")

    if not raw or raw not in source:
        issues.append("Original value missing from source row")

    try:
        parsed = Decimal(raw.strip("()").replace(",", ""))
        if raw.startswith("(") and raw.endswith(")"):
            parsed = -parsed
        if parsed != Decimal(str(amount)):
            issues.append("Amount mismatch")
    except (InvalidOperation, TypeError, ValueError):
        issues.append("Invalid amount")

    if not re.fullmatch(
        r"FY(?:19|20)\d{2}",
        str(record.get("financial_year") or "")
    ):
        issues.append("Invalid financial year")

    if record.get("reporting_basis") not in REPORTING_BASES:
        issues.append("Reporting basis unresolved")

    if record.get("unit") not in MONEY_UNITS:
        issues.append("Unit unresolved")

    page = record.get("source_page")
    if type(page) is not int or page < 1:
        issues.append("Invalid source page")

    return {
        "structurally_complete": not issues,
        "issues": issues,
        "calculation_ready": False,
        "status": "structural_candidate" if not issues else "incomplete"
    }

def audit_source_alignment(page, evidence, record):
    """Check extracted financial evidence against its PDF source."""

    from financial_evidence import (
        map_year_basis_columns,
        detect_money_unit,
    )

    issues = []

    structural = inspect_financial_record(record)

    if not structural["structurally_complete"]:
        issues.append("Structural validation failed")

    if record.get("metric_context") == "income_section_total":
        confirmed = income_section_total_evidence(page)

        if (
            confirmed is None
            or evidence.get("row_y") != confirmed["row_y"]
            or evidence.get("row_text") != confirmed["row_text"]
            or record.get("metric", "").casefold() != "total income"
        ):
            issues.append("Income section context mismatch")

    actual_page = page.number + 1

    if (
        record.get("source_page") != actual_page
        or evidence.get("page") != actual_page
    ):
        issues.append("Source page mismatch")

    if record.get("source_text") != evidence.get("row_text"):
        issues.append("Source row mismatch")

    mappings = map_year_basis_columns(page, evidence)

    matches = [
        item for item in mappings
        if item.get("value") == record.get("original_value")
        and item.get("financial_year") == record.get("financial_year")
        and item.get("reporting_basis") == record.get("reporting_basis")
    ]

    if len(matches) != 1:
        issues.append("Financial column mapping unresolved")

    else:
        expected_x = matches[0]["x"]

        matching_words = [
            word for word in page.get_text("words")
            if word[4] == record.get("original_value")
            and abs(word[0] - expected_x) <= 1
            and abs(word[1] - evidence["row_y"]) <= 6
        ]

        if not matching_words:
            issues.append("Value not found at expected PDF position")

    unit_info = detect_money_unit(page, evidence)

    if (
        unit_info is None
        or unit_info["unit"] != record.get("unit")
    ):
        issues.append("Monetary unit mismatch")

    return {
        "source_aligned": not issues,
        "issues": issues,
        "calculation_ready": False,
        "status": (
            "source_aligned_candidate"
            if not issues
            else "source_mismatch"
        ),
    }