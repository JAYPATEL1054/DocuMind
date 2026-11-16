
import re
from table_utils import split_row

VALID_NUMBER = re.compile(
    r"^\(?-?(?:\d+|\d{1,3}(?:,\d{2,3})+)(?:\.\d+)?\)?%?$"
)

tests = [
    ("15,145", True),
    ("11,059", True),
    ("1,03,489", True),
    ("(4,885)", True),
    ("2.10", True),
    ("11,9", False),
    ("29,", False),
    ("1,0000", False),
]

for number, expected in tests:
    actual = bool(VALID_NUMBER.fullmatch(number))
    assert actual == expected, f"Incorrect validation: {number}"
    print("PASS:", number, actual)

row = "Other current assets 2.10 15,145 11,9 4 0"

label, numbers = split_row(row)

invalid = [
    number for number in numbers
    if not VALID_NUMBER.fullmatch(number)
]

assert "11,9" in invalid

print("Invalid values detected:", invalid)
print("All number-validation tests passed.")

def row_has_invalid_numbers(line):
    label, numbers = split_row(line)
    return any(
        not VALID_NUMBER.fullmatch(number)
        for number in numbers
    )


assert row_has_invalid_numbers(
    "Other current assets 2.10 15,145 11,9 4 0"
)

assert not row_has_invalid_numbers(
    "Total assets 1,55,967 1,48,903"
)

print("Safe row rejection tests passed.")