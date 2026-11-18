
import re

SKIP_PHRASES = [
    "Annual Report",
    "Integrated Annual Report",
    "As at March",
    "March 31,"
]

MONEY_UNITS = {
    "crore",
    "lakh",
    "thousand",
    "million",
    "billion",
    "unspecified unit"
}

UNIT_SYMBOLS = {
    "₹": "₹",
    "%": "%",
    "times": "times",
    "days": "days"
}

NON_MONEY_UNITS = {
    "mt",
    "kl",
    "gj",
    "kwh",
    "mwh",
    "mw",
    "tj",
    "tonnes",
    "nos"
}

NUMBER = re.compile(
    r"^\(?-?\d[\d,]*(?:\.\d+)?\)?%?$"
)

VALID_NUMBER = re.compile(
    r"^\(?-?(?:\d+|\d{1,3}(?:,\d{2,3})+)(?:\.\d+)?\)?%?$"
)

YEAR = re.compile(
    r"FY\s*['’]?\s*(\d{4}|\d{2})"
)

HEADING = re.compile(
    r"^[IVX]{1,4}\s+([A-Z][A-Z &/,\-]{3,})"
)

PER_SHARE = re.compile(
    r"per\s+(?:equity\s+)?share|\beps\b",
    re.IGNORECASE
)

MONTHS = (
    "January|February|March|April|May|June|"
    "July|August|September|October|November|December"
)

DATE_AT_END = re.compile(
    rf"\b(?:{MONTHS})\s+\d{{1,2}},?\s+(?:19|20)\d{{2}}\s*$",
    re.IGNORECASE
)

SPLIT_YEAR_DATE = re.compile(
    rf"\b(?:{MONTHS})\s+[12]\s+[09]\s+\d\s+\d\s*$",
    re.IGNORECASE
)

BROKEN_NUMBER = re.compile(
    r"\b\d{1,3},\s+\d{3}\b"
)

NOTE_PATTERN = re.compile(
    r"\d{1,2}(?:\.\d{1,2}){1,2}"
)

AMOUNT_PATTERN = re.compile(
    r"\(?-?(?:\d{1,3}(?:,\d{3})+|\d+)\)?"
)

YEAR_PATTERN = re.compile(
    r"\b(?:FY\s*)?(?:19|20)\d{2}\b",
    re.IGNORECASE
)


def clean_text(text):
    return re.sub(
        r'\b(?!A |I )([A-Z]) ([a-z]+)',
        r'\1\2',
        text
    )


def detect_unit(text):
    patterns = [
        (r"in\s+\S{0,3}\s*crore", "crore"),
        (r"\bcrore\b", "crore"),
        (r"in\s+\S{0,3}\s*lakh", "lakh"),
        (r"\blakh\b", "lakh"),
        (r"in\s+\S{0,3}\s*000\b", "thousand"),
        (r"in\s+\S{0,3}\s*thousand", "thousand"),
        (r"in\s+\S{0,3}\s*million", "million"),
        (r"in\s+\S{0,3}\s*mn\b", "million"),
        (r"in\s+\S{0,3}\s*billion", "billion"),
        (r"in\s+\S{0,3}\s*bn\b", "billion")
    ]

    for pattern, unit in patterns:
        if re.search(pattern, text, re.IGNORECASE):
            return unit

    return "unspecified unit"


def find_title(lines):
    for line in lines[:8]:
        if (
            len(line) >= 12
            and " " in line
            and line == line.upper()
            and not re.search(r"\d", line)
        ):
            return line

    return ""


def split_row(line):
    tokens = line.split()
    numbers = []

    while tokens and NUMBER.match(tokens[-1]):
        numbers.insert(0, tokens.pop())

    return " ".join(tokens), numbers


def is_plain_int(token):
    return bool(
        re.fullmatch(
            r"\d{1,3}|\(\d{1,3}\)",
            token
        )
    )


def drop_note_refs(numbers):
    while (
        len(numbers) > 2
        and numbers[0] != "0"
        and is_plain_int(numbers[0])
        and any("," in n or "." in n for n in numbers[1:])
    ):
        numbers = numbers[1:]

    return numbers


def looks_glued(numbers):
    return any(
        re.fullmatch(r"\d{5,}", n)
        for n in numbers
    )


def header_years(line):
    found = YEAR.findall(line)
    rest = YEAR.sub("", line)

    if (
        len(found) >= 2
        and not re.search(r"\d", rest)
        and len(rest) <= 40
    ):
        return [
            "FY" + (y if len(y) == 4 else "20" + y)
            for y in found
        ]

    return None


def clean_note_row(line, header):
    label, numbers = split_row(line)

    years = YEAR_PATTERN.findall(header)

    has_note_column = bool(
        re.search(
            r"\bNotes?\b",
            header,
            re.IGNORECASE
        )
    )

    if (
        has_note_column
        and len(years) == 2
        and len(numbers) == 3
        and NOTE_PATTERN.fullmatch(numbers[0])
        and all(
            AMOUNT_PATTERN.fullmatch(n)
            for n in numbers[1:]
        )
    ):
        numbers = numbers[1:]

        label = re.sub(
            r"\s+\d{1,2}(?:\.\d{1,2}){1,2},?$",
            "",
            label
        )

    if (
        has_note_column
        and len(years) == 2
        and len(numbers) == 2
    ):
        label = re.sub(
            r"\s+\d{1,2}(?:\.\d{1,2}){1,2}(?:\s+and)?$",
            "",
            label
        )

    return label, numbers


def clean_investment_footnote_row(line, note_ids, expected_columns=2):
    label, numbers = split_row(line)

    if expected_columns != 2 or len(numbers) != 3:
        return label, numbers

    match = re.search(
        r"(?<!\S)(\d{1,2})[ \t]{2,}([\d,]+)[ \t]{2,}([\d,]+)\s*$",
        line
    )

    if not match or match.group(1) not in note_ids:
        return label, numbers

    prefix = line[:match.start()]

    investment_pattern = (
        r"^\s*[\d,]+\s+"
        r"(?:[A-Z]{3}|[A-Z]{1,2}\s+[A-Z]{1,2})\s+"
        r"(?:\d+(?:\.\d+)?|-)\s+\S+"
    )

    if re.match(investment_pattern, prefix):
        return label, numbers[1:]

    return label, numbers


def is_noisy_heading(line, line_position):
    cleaned = clean_text(line)
    label, numbers = split_row(cleaned)

    fragments = [
        word for word in label.split()
        if word.isalpha() and len(word) <= 2
    ]

    return (
        line_position <= 5
        and len(numbers) in (2, 3)
        and all(
            re.fullmatch(r"\d{1,2}", n)
            for n in numbers
        )
        and len(fragments) >= 3
    )


def build_table_sentences(text, page_number, note_ids=None):
    page_unit = detect_unit(text)

    lines = [
        line.strip()
        for line in text.split("\n")
    ]

    title = find_title(lines)
    section = ""
    years = []
    sentences = []
    table_header = ""

    for index, line in enumerate(lines):

        if not line:
            continue

        if is_noisy_heading(line, index + 1):
            continue

        is_note_header = bool(
            re.search(
                r"\bParticulars\b",
                line,
                re.IGNORECASE
            )
            and re.search(
                r"\bNotes?\b",
                line,
                re.IGNORECASE
            )
        )

        if (
            any(
                phrase in line
                for phrase in SKIP_PHRASES
            )
            and not is_note_header
        ):
            continue

        if is_note_header:
            table_header = line

            if index + 1 < len(lines):
                table_header += " " + lines[index + 1]

            header_years_found = YEAR.findall(table_header)
            if len(header_years_found) == 2:
                years = [
                    "FY" + (y if len(y) == 4 else "20" + y)
                    for y in header_years_found
                ]

            continue

        if DATE_AT_END.search(line):
            continue
        
        if SPLIT_YEAR_DATE.search(clean_text(line)):
            continue

        if BROKEN_NUMBER.search(line):
            continue

        new_years = header_years(line)

        if new_years:
            years = new_years
            continue

        if table_header:
            label, numbers = clean_note_row(
                line,
                table_header
            )
        else:
            label, numbers = split_row(line)
        
        if note_ids and len(numbers) == 3:
            cleaned_label, cleaned_numbers = clean_investment_footnote_row(
                line, note_ids
            )

            if len(cleaned_numbers) == 2:
                label, numbers = cleaned_label, cleaned_numbers

        if len(numbers) < 2:
            heading = HEADING.match(line)

            if heading:
                section = heading.group(1).strip()

            continue

        if looks_glued(numbers):
            continue

        if any(
            not VALID_NUMBER.fullmatch(number)
            for number in numbers
        ):
            continue

        numbers = drop_note_refs(numbers)

        if len(numbers) < 2:
            continue

        unit_symbol = None
        label_tokens = label.split()

        if (
            label_tokens
            and label_tokens[-1].lower() in UNIT_SYMBOLS
        ):
            unit_symbol = UNIT_SYMBOLS[
                label_tokens.pop().lower()
            ]

            label = " ".join(label_tokens)

        elif (
            label_tokens
            and label_tokens[-1].lower() in NON_MONEY_UNITS
        ):
            unit_symbol = label_tokens.pop().upper()

            if (
                label_tokens
                and label_tokens[-1] in (
                    "‘000",
                    "’000",
                    "'000"
                )
            ):
                label_tokens.pop()
                unit_symbol = "thousand " + unit_symbol

            label = " ".join(label_tokens)

        elif all(n.endswith("%") for n in numbers):
            unit_symbol = "%"

        if (
            len(label) < 3
            or not re.search(r"[A-Za-z]", label)
        ):
            continue

        per_share = PER_SHARE.search(label) or (
            PER_SHARE.search(section)
            and label.lower() in ("basic", "diluted")
        )

        if unit_symbol:
            unit = unit_symbol

        elif per_share:
            unit = "₹ per share"

        else:
            unit = page_unit

        parts = [
            p for p in (title, section)
            if p
        ]

        prefix = (
            ", ".join(parts) + " | "
            if parts else ""
        )

        if years and len(years) == len(numbers):

            values = ", ".join(
                f"{y} = {n}"
                for y, n in zip(years, numbers)
            )

            sentence = (
                f"{prefix}{label} ({unit}): {values}"
            )

        elif unit in MONEY_UNITS:

            values = ", ".join(
                f"{n} {unit}"
                for n in numbers
            )

            sentence = (
                f"{prefix}{label}: {values}"
            )

        else:

            values = ", ".join(numbers)

            sentence = (
                f"{prefix}{label} ({unit}), "
                f"values in printed order: {values}"
            )

        sentences.append({
            "text": sentence,
            "page": page_number
        })

    return sentences
