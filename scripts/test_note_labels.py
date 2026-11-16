
import re

from table_utils import clean_note_row


def clean_note_label(line, header):
    label, numbers = clean_note_row(line, header)

    has_note_column = bool(
        re.search(
            r"\bNotes?\b",
            header,
            re.IGNORECASE
        )
    )

    year_count = len(re.findall(
        r"\b(?:FY\s*)?(?:19|20)\d{2}\b",
        header,
        re.IGNORECASE
    ))

    if (
        has_note_column
        and year_count == 2
        and len(numbers) == 2
    ):
        label = re.sub(
            r"\s+\d{1,2}(?:\.\d{1,2}){1,2}(?:\s+and)?$",
            "",
            label
        )

    return label, numbers


header = "Particulars Note As at March 31, 2026 2025"

tests = [
    (
        "Goodwill 2.4.1 and 2.1 12,117 10,106",
        header,
        "Goodwill",
        ["12,117", "10,106"]
    ),
    (
        "Other intangible assets 2.4.2 2,825 2,766",
        header,
        "Other intangible assets",
        ["2,825", "2,766"]
    ),
    (
        "Finance cost 207 221",
        "Metric 2026 2025",
        "Finance cost",
        ["207", "221"]
    )
]


for index, test in enumerate(tests, start=1):
    line, table_header, expected_label, expected_numbers = test

    label, numbers = clean_note_label(line, table_header)

    assert label == expected_label, (
        f"Test {index}: Wrong label: {label!r}"
    )

    assert numbers == expected_numbers, (
        f"Test {index}: Wrong numbers: {numbers}"
    )

    print(f"PASS Test {index}: {label} {numbers}")


print(f"All {len(tests)} note-label tests passed.")
