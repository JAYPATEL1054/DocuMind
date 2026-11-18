"""Position-aware financial evidence extraction from PDF pages."""

import re

NUMBER = re.compile(
    r"^\(?-?\d[\d,]*(?:\.\d+)?\)?%?$"
)


def extract_metric_rows(page, metric, min_values=2):
    """Find rows containing a requested metric and numeric values."""

    words = page.get_text("words")
    metric_words = metric.lower().split()

    if not metric_words:
        return []

    metric_pattern = re.compile(
        r"\b" + r"\s+".join(
            re.escape(word) for word in metric_words
        ) + r"\b",
        re.IGNORECASE,
    )

    results = []
    seen = set()

    for anchor in words:
        if anchor[4].lower().strip(":") != metric_words[0]:
            continue

        y = anchor[1]

        same_row = sorted(
            (
                word for word in words
                if abs(word[1] - y) <= 6
                and word[5] == anchor[5]
            ),
            key=lambda word: word[0],
        )

        row_text = " ".join(word[4] for word in same_row)

        if not metric_pattern.search(row_text):
            continue

        values = [
            {
                "x": round(word[0], 1),
                "text": word[4],
            }
            for word in same_row
            if NUMBER.fullmatch(word[4])
        ]

        if len(values) < min_values:
            continue

        row_key = round(y, 1)

        if row_key in seen:
            continue

        seen.add(row_key)

        results.append({
            "page": page.number + 1,
            "row_y": round(y, 1),
            "metric": metric,
            "row_text": row_text,
            "values": values,
            "year_verified": False,
            "basis_verified": False,
            "unit_verified": False,
        })

    return results


def _map_year_basis_columns_base(page, evidence):
    """Map numeric cells to explicit year and reporting-basis headers.

    Returns [] when the column alignment is ambiguous.
    """
    words = page.get_text("words")
    values = evidence["values"]
    row_y = evidence["row_y"]

    year_words = []

    for word in words:
        token = word[4].strip("()[]{}.,'")

        if (
            re.fullmatch(r"(?:19|20)\d{2}", token)
            and row_y - 90 <= word[1] < row_y - 4
        ):
            year_words.append((word, token))

    candidates = []

    for anchor, _ in year_words:
        group = sorted(
            [
                (word, year)
                for word, year in year_words
                if abs(word[1] - anchor[1]) <= 3
            ],
            key=lambda item: item[0][0]
        )

        if len(group) != len(values):
            continue

        differences = [
            abs(value["x"] - item[0][0])
            for value, item in zip(values, group)
        ]

        if any(difference > 30 for difference in differences):
            offsets = [
                item[0][0] - value["x"]
                for value, item in zip(values, group)
            ]

            if (
                any(abs(offset) > 45 for offset in offsets)
                or max(offsets) - min(offsets) > 8
            ):
                continue

        candidates.append((
            sum(differences),
            group
        ))

    if not candidates:
        return []

    _, matched_years = min(candidates, key=lambda item: item[0])

    header_y = matched_years[0][0][1]

    basis_words = [
        (word[4].strip("():").lower(), word[0])
        for word in words
        if header_y - 55 <= word[1] < header_y - 3
        and word[4].strip("():").lower()
        in ("standalone", "consolidated")
    ]

    basis_positions = {
        name: x for name, x in basis_words
    }

    mapped = []

    for value, (header, year) in zip(values, matched_years):
        basis = None

        if {"standalone", "consolidated"} <= set(basis_positions):
            basis = min(
                basis_positions,
                key=lambda name: abs(
                    basis_positions[name] - value["x"]
                )
            )

        mapped.append({
            "value": value["text"],
            "x": value["x"],
            "financial_year": "FY" + year,
            "reporting_basis": basis,
            "source_page": evidence["page"]
        })

    return mapped



def detect_money_unit(page, evidence, lookback=180):
    """Find monetary unit candidates near a financial table row.

    Returns None when the unit is missing or ambiguous.
    Does not infer currency or reporting basis.
    """
    values = evidence.get("values", [])
    row_y = evidence.get("row_y")

    if not values or row_y is None:
        return None

    left = min(value["x"] for value in values) - 200
    right = max(value["x"] for value in values) + 100


    # Detect thousands expressed as "in '000" in table headers.
    thousand_headers = []

    for block in page.get_text("dict")["blocks"]:
        for line in block.get("lines", []):
            text = "".join(
                span.get("text", "")
                for span in line.get("spans", [])
            )

            if not re.search(
                r"\bin\s*[^\w\s]?000\b",
                text,
                re.IGNORECASE,
            ):
                continue

            header_bottom = line["bbox"][3]

            if (
                0 <= row_y - header_bottom <= lookback
                and line["bbox"][0] <= right
                and line["bbox"][2] >= left
            ):
                thousand_headers.append(text.strip())

    if len(thousand_headers) > 1:
        return None

    if len(thousand_headers) == 1:
        return {
            "unit": "thousand",
            "source_page": evidence["page"],
            "header_token": thousand_headers[0],
            "status": "header_candidate",
            "verified": False,
        }

    units = {
        "crore": "crore",
        "crores": "crore",
        "lakh": "lakh",
        "lakhs": "lakh",
        "million": "million",
        "millions": "million",
        "billion": "billion",
        "billions": "billion",
        "thousand": "thousand",
        "thousands": "thousand",
    }

    candidates = []

    for word in page.get_text("words"):
        x, y, token = word[0], word[1], word[4]

        if not (row_y - lookback <= y < row_y - 5):
            continue

        if not (left <= x <= right):
            continue

        normalized = re.sub(
            r"[^a-z]", "", token.lower()
        )

        if normalized in units:
            candidates.append({
                "unit": units[normalized],
                "header_token": token,
                "x": round(x, 1),
                "y": round(y, 1),
            })

    unique_units = {
        candidate["unit"] for candidate in candidates
    }

    if len(unique_units) != 1:
        return None

    closest = min(
        candidates,
        key=lambda candidate: row_y - candidate["y"]
    )

    return {
        "unit": closest["unit"],
        "source_page": evidence["page"],
        "header_token": closest["header_token"],
        "status": "header_candidate",
        "verified": False,
    }



def build_financial_records(page, evidence):
    """Combine extracted values with source metadata.

    Candidate metadata is never treated as fully verified.
    """
    from decimal import Decimal, InvalidOperation

    mappings = map_year_basis_columns(page, evidence)
    unit_info = detect_money_unit(page, evidence)

    records = []

    for item in mappings:
        raw = item["value"].strip()

        if not re.fullmatch(
            r"\(?-?\d[\d,]*(?:\.\d+)?\)?",
            raw
        ):
            continue

        negative = raw.startswith("(") and raw.endswith(")")
        cleaned = raw.strip("()").replace(",", "")

        try:
            amount = Decimal(cleaned)
        except InvalidOperation:
            continue

        if negative:
            amount = -amount

        basis = item.get("reporting_basis")
        unit = unit_info["unit"] if unit_info else None

        records.append({
            "metric": evidence["metric"],
            "amount": str(amount),
            "original_value": raw,
            "financial_year": item["financial_year"],
            "reporting_basis": basis,
            "unit": unit,
            "source_page": evidence["page"],
            "source_text": evidence["row_text"],
            "validation": {
                "year": "header_candidate",
                "basis": (
                    "header_candidate"
                    if basis else "unresolved"
                ),
                "unit": (
                    "header_candidate"
                    if unit else "unresolved"
                ),
                "metric": "unverified",
            },
            "calculation_ready": False,
        })

    from financial_validation import inspect_financial_record

    for record in records:
        record["structural_validation"] = inspect_financial_record(record)

    return records



def financial_section_basis(page):
    """Identify the active financial-statement section from PDF bookmarks."""
    import re


    # Identify explicit financial-statement headings on this page.
    header_lines = [
        " ".join(line.split()).casefold()
        for line in page.get_text(
            "text", sort=True
        ).splitlines()[:10]
    ]


    profit_and_loss_basis = {
        line.split()[0]
        for line in header_lines
        if line in (
            "standalone profit and loss account",
            "consolidated profit and loss account",
        )
    }

    if len(profit_and_loss_basis) == 1:
        return next(iter(profit_and_loss_basis))

    if len(profit_and_loss_basis) > 1:
        return None


    statement_basis = {
        match.group(1)
        for line in header_lines
        for match in re.finditer(
            r"\b(standalone|consolidated)\s+statement\s+"
            r"of\s+profit\s+and\s+loss\b",
            line,
        )
    }

    if len(statement_basis) == 1:
        return next(iter(statement_basis))

    if len(statement_basis) > 1:
        return None

    page_header_basis = {
        line.split()[0]
        for line in header_lines
        if line in (
            "standalone financial statements",
            "consolidated financial statements",
        )
    }

    if len(page_header_basis) == 1:
        return next(iter(page_header_basis))

    if len(page_header_basis) > 1:
        return None

    document = page.parent

    if document is None:
        return None

    page_number = page.number + 1
    active_basis = None
    active_level = None

    for level, title, start_page in document.get_toc():
        if start_page > page_number:
            break

        if active_level is not None and level <= active_level:
            active_basis = None
            active_level = None

        match = re.search(
            r"\b(standalone|consolidated)\s+financial\s+statements\b",
            title,
            re.IGNORECASE,
        )

        if match:
            active_basis = match.group(1).lower()
            active_level = level

    return active_basis



def _map_fiscal_range_columns(page, evidence):
    """Match financial-year range headers to their numeric columns."""
    import re

    row_y = evidence.get("row_y")
    values = evidence.get("values") or []

    if not isinstance(row_y, (int, float)) or len(values) < 2:
        return []

    matches = []

    for word in page.get_text("words"):
        token = str(word[4]).strip("()")

        year = re.fullmatch(
            r"(20\d{2})[-–](\d{2}|20\d{2})",
            token
        )

        if not year:
            continue

        start = int(year.group(1))
        ending = year.group(2)
        end = int(
            ending if len(ending) == 4
            else str(start)[:2] + ending
        )

        if end != start + 1:
            continue

        if not 0 < row_y - word[1] <= 200:
            continue

        aligned = [
            value for value in values
            if re.fullmatch(
                r"\(?\d[\d,]*(?:\.\d+)?\)?",
                str(value["text"])
            )
            and abs(value["x"] - word[0]) <= 25
        ]

        if len(aligned) != 1:
            continue

        matches.append({
            "year": f"FY{end}",
            "x": word[0],
            "y": word[1],
            "value": aligned[0]
        })

    if not matches:
        return []

    nearest_y = max(item["y"] for item in matches)

    selected = [
        item for item in matches
        if abs(item["y"] - nearest_y) <= 3
    ]

    if len(selected) != 2:
        return []

    if len({item["year"] for item in selected}) != 2:
        return []

    if len({item["value"]["x"] for item in selected}) != 2:
        return []

    return [
        {
            "value": item["value"]["text"],
            "x": item["value"]["x"],
            "financial_year": item["year"],
            "reporting_basis": None,
        }
        for item in sorted(selected, key=lambda i: i["x"])
    ]



def _map_statement_year_subcolumns(page, evidence):
    """Match two year columns when a row also contains note references."""
    values = evidence.get("values", [])
    row_y = evidence.get("row_y")

    if len(values) < 3 or row_y is None:
        return []

    years = []

    for word in page.get_text("words"):
        token = word[4].strip("()[]{}.,'")

        if (
            re.fullmatch(r"(?:19|20)\d{2}", token)
            and row_y - 130 <= word[1] < row_y - 4
        ):
            years.append((word[0], word[1], token))

    candidates = []

    for x1, y1, year1 in years:
        for x2, y2, year2 in years:
            if (
                x1 >= x2
                or abs(y1 - y2) > 3
                or abs(int(year1) - int(year2)) != 1
            ):
                continue

            first = min(values, key=lambda v: abs(v["x"] - x1))
            second = min(values, key=lambda v: abs(v["x"] - x2))

            if first["x"] >= second["x"]:
                continue

            offset1 = x1 - first["x"]
            offset2 = x2 - second["x"]

            if (
                max(abs(offset1), abs(offset2)) > 35
                or abs(offset1 - offset2) > 8
            ):
                continue

            candidates.append((
                first, second, year1, year2
            ))

    if len(candidates) != 1:
        return []

    first, second, year1, year2 = candidates[0]

    return [
        {
            "value": value["text"],
            "x": value["x"],
            "financial_year": "FY" + year,
            "reporting_basis": None,
            "source_page": evidence["page"],
        }
        for value, year in (
            (first, year1),
            (second, year2),
        )
    ]


def map_year_basis_columns(page, evidence):
    """Preserve table mappings and fill missing basis from PDF sections."""
    mappings = _map_year_basis_columns_base(page, evidence)
    if not mappings:
        mappings = _map_fiscal_range_columns(page, evidence)
    if not mappings:
        mappings = _map_statement_year_subcolumns(page, evidence)
    section_basis = financial_section_basis(page)

    if not section_basis:
        return mappings

    return [
        {
            **item,
            "reporting_basis": (
                item.get("reporting_basis") or section_basis
            ),
        }
        for item in mappings
    ]
