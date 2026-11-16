
import re

BROKEN_NUMBER = re.compile(
    r"\b\d{1,3},\s+\d{3}\b"
)


def has_broken_number(line):
    return bool(BROKEN_NUMBER.search(line))


tests = [
    ("Profit for the year 29, 211 25,568", True),
    ("Profit for the year 29,211 25,568", False),
    ("Income tax expense 2.17 9,546 9,873", False),
    ("Revenue 20,00,00,000 15,00,00,000", False),
]

for line, expected in tests:
    actual = has_broken_number(line)

    assert actual == expected, (
        f"FAILED: {line}"
    )

    print("PASS:", line)

print("All broken-number tests passed.")
