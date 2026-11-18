
"""Calculations using approved, comparable financial records."""

from decimal import Decimal, InvalidOperation

TO_CRORE = {
    "crore": Decimal("1"),
    "lakh": Decimal("0.01"),
    "thousand": Decimal("0.0001"),
    "million": Decimal("0.1"),
    "billion": Decimal("100"),
}


def compare_financial_records(records):
    """Rank approved financial amounts in crore.

    Reject incomplete or incompatible comparisons.
    """
    if len(records) < 2:
        raise ValueError("At least two companies are required")

    required = {
        "company", "metric", "financial_year",
        "reporting_basis", "currency", "unit",
        "amount", "source_page"
    }

    for record in records:
        if not required <= record.keys():
            raise ValueError("Missing financial record fields")

        if record.get("calculation_ready") is not True:
            raise ValueError("Financial evidence is not approved")

        if record["unit"] not in TO_CRORE:
            raise ValueError("Unsupported monetary unit")

        if record["reporting_basis"] not in (
            "standalone", "consolidated"
        ):
            raise ValueError("Unresolved reporting basis")

        if record["currency"] != "INR":
            raise ValueError("Unsupported or unresolved currency")

        if not isinstance(record["source_page"], int) or record["source_page"] < 1:
            raise ValueError("Invalid source page")

    for field in (
        "metric", "financial_year",
        "reporting_basis", "currency"
    ):
        if len({
            str(record[field]).strip().lower()
            for record in records
        }) != 1:
            raise ValueError("Incompatible " + field)

    companies = [record["company"] for record in records]

    if len(set(companies)) != len(companies):
        raise ValueError("Duplicate company records")

    results = []

    for record in records:
        try:
            amount = Decimal(str(record["amount"]))
            value_crore = amount * TO_CRORE[record["unit"]]

            if not value_crore.is_finite():
                raise ValueError("Invalid financial amount")

        except (InvalidOperation, TypeError):
            raise ValueError("Invalid financial amount")

        results.append({
            "company": record["company"],
            "amount_crore": str(value_crore),
            "source_page": record["source_page"],
        })

    results.sort(
        key=lambda item: Decimal(item["amount_crore"]),
        reverse=True
    )

    return {
        "metric": records[0]["metric"],
        "financial_year": records[0]["financial_year"],
        "reporting_basis": records[0]["reporting_basis"],
        "currency": "INR",
        "unit": "crore",
        "ranking": results,
    }



def calculate_year_over_year(current, previous):
    """Calculate YoY growth using approved financial evidence."""
    import re

    fields = ("company", "metric", "reporting_basis", "currency")

    for record in (current, previous):
        if record.get("calculation_ready") is not True:
            raise ValueError("Unapproved financial record")

        if not record.get("source_alignment", {}).get("source_aligned"):
            raise ValueError("Source alignment missing")

        if record.get("currency") != "INR":
            raise ValueError("Currency unresolved")

        if record.get("unit") not in TO_CRORE:
            raise ValueError("Unsupported monetary unit")

        if type(record.get("source_page")) is not int or record["source_page"] < 1:
            raise ValueError("Invalid source page")

        if not re.fullmatch(r"FY20\d{2}", str(record.get("financial_year"))):
            raise ValueError("Invalid financial year")

    if any(
        not current.get(field)
        or current.get(field) != previous.get(field)
        for field in fields
    ):
        raise ValueError("Incompatible financial records")

    current_year = int(current["financial_year"][2:])
    previous_year = int(previous["financial_year"][2:])

    if current_year - previous_year != 1:
        raise ValueError("Financial years must be consecutive")

    try:
        a = Decimal(str(current["amount"])) * TO_CRORE[current["unit"]]
        b = Decimal(str(previous["amount"])) * TO_CRORE[previous["unit"]]
    except (InvalidOperation, TypeError, KeyError) as exc:
        raise ValueError("Invalid financial amount") from exc

    if not a.is_finite() or not b.is_finite() or b <= 0:
        raise ValueError("Invalid calculation baseline")

    change = a - b
    growth = (change / b * 100).quantize(Decimal("0.01"))

    return {
        "company": current["company"],
        "metric": current["metric"],
        "financial_year": current["financial_year"],
        "previous_year": previous["financial_year"],
        "reporting_basis": current["reporting_basis"],
        "currency": "INR",
        "current_amount_crore": str(a),
        "previous_amount_crore": str(b),
        "change_crore": str(change),
        "growth_percent": str(growth),
        "source_pages": [
            current["source_page"],
            previous["source_page"],
        ],
    }
