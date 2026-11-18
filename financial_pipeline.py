
"""Dynamic financial evidence processing."""

from financial_evidence import (
    extract_metric_rows,
    build_financial_records,
)
from financial_validation import audit_source_alignment



def resolve_currency(page, evidence):
    """Resolve INR from nearby PDF currency-font evidence."""
    import re

    row_y = evidence.get("row_y")

    if not isinstance(row_y, (int, float)):
        return None

    for block in page.get_text("dict")["blocks"]:
        for line in block.get("lines", []):
            spans = line.get("spans", [])
            text = "".join(span.get("text", "") for span in spans)

            if not (
                re.search(r"\bcrores?\b", text, re.I)
                or re.search(r"\bin\s*[^\w\s]*000\b", text, re.I)
                or re.search(r"\bmillions?\b", text, re.I)
            ):
                continue

            rupee_glyph = any(
                (
                    (
                        span.get("font") == "ITFRupee"
                        and span.get("text", "").strip() in {"H", "I", "C"}
                    )
                    or (
                        span.get("font") in {"RupeeForadian", "Rupee"}
                        and span.get("text", "").strip() == "`"
                    )
                )
                for span in spans
            )

            if not rupee_glyph:
                continue

            header_bottom = line["bbox"][3]

            if 0 <= row_y - header_bottom <= 180:
                return "INR"

    return None



def approve_financial_record(page, evidence, record):
    """Approve only source-checked financial evidence."""
    from financial_validation import inspect_financial_record
    from financial_evidence import detect_money_unit

    structural = inspect_financial_record(record)
    alignment = audit_source_alignment(page, evidence, record)
    unit_info = detect_money_unit(page, evidence)

    return bool(
        structural["structurally_complete"]
        and alignment["source_aligned"]
        and record.get("currency") == "INR"
        and resolve_currency(page, evidence) == "INR"
        and record.get("unit") in {"crore", "thousand", "million"}
        and unit_info is not None
        and unit_info.get("unit") == record.get("unit")
    )


def collect_financial_candidates(page, metric, company):
    """Extract and audit financial evidence from a PDF page."""
    results = []

    evidence_rows = extract_metric_rows(page, metric)

    if metric.strip().casefold() == "total income":
        from financial_validation import income_section_total_evidence

        candidate = income_section_total_evidence(page)

        if candidate is not None:
            evidence_rows.append({
                **candidate,
                "metric": metric,
                "metric_context": "income_section_total",
            })

    for evidence in evidence_rows:
        records = build_financial_records(page, evidence)

        for record in records:
            if evidence.get("metric_context") == "income_section_total":
                from financial_validation import inspect_financial_record

                record["metric_context"] = "income_section_total"
                record["structural_validation"] = (
                    inspect_financial_record(record)
                )

            record["company"] = company
            record["currency"] = resolve_currency(page, evidence)

            record["source_alignment"] = audit_source_alignment(
                page, evidence, record
            )

            # Source alignment alone is not financial approval.
            record["calculation_ready"] = approve_financial_record(page, evidence, record)

            results.append(record)

    return results
