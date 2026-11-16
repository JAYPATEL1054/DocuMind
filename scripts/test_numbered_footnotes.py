
from table_utils import split_row


def extract_with_footnotes(line, year_columns, note_ids):
    label, numbers = split_row(line)

    if (
        len(numbers) == year_columns + 1
        and numbers[0] in note_ids
    ):
        numbers = numbers[1:]

    return label, numbers


tests = [
    (
        "TRIL Bengaluru Real Estate Five Limited 1 3 3",
        2,
        {"1"},
        ["3", "3"]
    ),
    (
        "TRIL Bengaluru Real Estate Six Limited 1 14 14",
        2,
        {"1"},
        ["14", "14"]
    ),
    (
        "Total assets 1 3 3",
        3,
        {"1"},
        ["1", "3", "3"]
    ),
    (
        "Total assets 1 3 3",
        2,
        set(),
        ["1", "3", "3"]
    )
]


for index, (line, years, notes, expected) in enumerate(tests, 1):
    label, numbers = extract_with_footnotes(
        line,
        years,
        notes
    )

    assert numbers == expected, (
        f"Test {index}: expected {expected}, got {numbers}"
    )

    print(f"PASS Test {index}: {numbers}")


print(f"All {len(tests)} footnote tests passed.")
