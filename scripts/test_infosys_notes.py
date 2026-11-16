
import re
from table_utils import split_row

NOTE = re.compile(
    r"\d{1,2}(?:\.\d{1,2}){1,2}"
)

GROUPED_AMOUNT = re.compile(
    r"\(?-?\d{1,3}(?:,\d{3})+\)?"
)

YEAR_PATTERN = re.compile(
    r"\b(?:FY\s*)?(?:19|20)\d{2}\b",
    re.IGNORECASE
)


def clean_note_row(line, header):
    label, numbers = split_row(line)


    has_note_column = bool(
        re.search(
            r"\bNote\b",
            header,
            re.IGNORECASE
        )
    )


    year_count = len(YEAR_PATTERN.findall(header))

    
    if (
        has_note_column
        and year_count < 3
        and len(numbers) == 3
        and NOTE.fullmatch(numbers[0])
        and (
            all(
                GROUPED_AMOUNT.fullmatch(n)
                for n in numbers[1:]
            )
            or (
                year_count == 2
                and all(
                    re.fullmatch(r"\d+", n)
                    for n in numbers[1:]
                )
            )
        )
    ):
        numbers = numbers[1:]

        label = re.sub(
            r"\s+\d{1,2}(?:\.\d{1,2}){1,2},?$",
            "",
            label
        )

    return label, numbers



note_header = "Particulars Note Year ended March 31,"


year_header = "Metric FY2024 FY2025 FY2026"


tests = [
    (
        "Income tax expense 2.17 9,546 9,873",
        note_header,
        "Income tax expense",
        ["9,546", "9,873"]
    ),

    (
        "Depreciation and Amortization 2.1, 2.3 2,394 2,619",
        note_header,
        "Depreciation and Amortization",
        ["2,394", "2,619"]
    ),
    (
        "Return on assets 1.25 2.50",
        year_header,
        "Return on assets",
        ["1.25", "2.50"]
    ),
    (
        "Three-year metric 2.17 9,546 9,873",
        year_header,
        "Three-year metric",
        ["2.17", "9,546", "9,873"]
    ),
    (
        "Total income 2.17 9,546 9,873",
        "Particulars Note FY2024 FY2025 FY2026",
        "Total income",
        ["2.17", "9,546", "9,873"]
    ),
    (
        "Total income 2.17 9,546 9,873",
        "Particulars Note 2024 2025 2026",
        "Total income",
        ["2.17", "9,546", "9,873"]
    ),
    (
        "Loans 2.6 6 16",
        "Particulars Note As at March 31, 2026 2025",
        "Loans",
        ["6", "16"]
    ),
    (
        "Finance cost 207 221",
        "Metric 2026 2025",
        "Finance cost",
        ["207", "221"]
    ),
    (
        "Stock compensation expense 2.12 846 712",
        note_header + " 2026 2025",
        "Stock compensation expense",
        ["846", "712"]
    ),
]


for index, test in enumerate(tests, start=1):
    line, header, expected_label, expected_numbers = test

    label, numbers = clean_note_row(line, header)

    assert label == expected_label, (
        f"Test {index} failed: "
        f"Expected label {expected_label!r}, got {label!r}"
    )

    assert numbers == expected_numbers, (
        f"Test {index} failed: "
        f"Expected numbers {expected_numbers}, got {numbers}"
    )

    print(f"PASS Test {index}: {label} {numbers}")


print(f"All {len(tests)} safety tests passed.")