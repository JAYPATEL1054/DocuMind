
import re

MONTHS = (
    "January|February|March|April|May|June|"
    "July|August|September|October|November|December"
)

DATE_AT_END = re.compile(
    rf"\b(?:{MONTHS})\s+\d{{1,2}},?\s+(?:19|20)\d{{2}}\s*$",
    re.IGNORECASE
)


def is_date_row(line):
    return bool(DATE_AT_END.search(line))


test_cases = [
    ("Appointed: April 1, 1977", True),
    ("Appointed: July 21, 2017", True),
    ("Business hours on March 18, 2026", True),
    ("Revenue: 267,021 250,000", False),
    ("Dividend per share: 110.00 126.00", False),
    ("Revenue as of March 31, 2026 100 200", False),
]

for line, expected in test_cases:
    actual = is_date_row(line)
    assert actual == expected, (
        f"FAILED: {line} | Expected {expected}, got {actual}"
    )
    print("PASS:", line)

print("All date-filter tests passed.")
