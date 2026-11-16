
import re
from table_utils import clean_text

MONTHS = (
    "January|February|March|April|May|June|"
    "July|August|September|October|November|December"
)

SPLIT_YEAR_DATE = re.compile(
    rf"\b(?:{MONTHS})\s+[12]\s+[09]\s+\d\s+\d\s*$",
    re.IGNORECASE
)


def has_split_year_date(line):
    cleaned = clean_text(line)
    return bool(SPLIT_YEAR_DATE.search(cleaned))


tests = [
    (
        "statem ents of Tata Consul tancy Serv i ces "
        "L i m i ted f or th e y ear end ed 31 M arch 2 0 2 6",
        True
    ),
    (
        "Financial statements for year ended 31 March 2026",
        False
    ),
    (
        "Revenue from operations 267,021 250,000",
        False
    ),
    (
        "Units sold 2 8 3 6",
        False
    ),
    (
        "Financial statements ended 31 December 2 0 2 5",
        True
    )
]

for index, (line, expected) in enumerate(tests, 1):
    actual = has_split_year_date(line)

    assert actual == expected, (
        f"Test {index}: Expected {expected}, got {actual}"
    )

    print(f"PASS Test {index}: {actual}")

print(f"All {len(tests)} split-year tests passed.")
