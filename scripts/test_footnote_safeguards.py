
import re
from pypdf import PdfReader
from table_utils import split_row

reader = PdfReader("data/tcs_annual_report_2025_26.pdf")

lines = (reader.pages[263].extract_text() or "").splitlines()
start = next(i for i, line in enumerate(lines) if line.strip() == "Notes:")

note_ids = set()

for line in lines[start + 1:]:
    match = re.match(r"^\s*(\d{1,2})\.\s", line)
    if match:
        note_ids.add(match.group(1))

amount_pattern = re.compile(
    r"(?<!\S)(\d{1,2})[ \t]{2,}([\d,]+)[ \t]{2,}([\d,]+)\s*$"
)

investment_pattern = re.compile(
    r"^\s*[\d,]+\s+(?:[A-Z]{3}|[A-Z]{1,2}\s+[A-Z]{1,2})\s+"
    r"(?:\d+(?:\.\d+)?|-)\s+\S+"
)


def extract_values(line):
    label, numbers = split_row(line)
    match = amount_pattern.search(line)

    if not match:
        return numbers

    prefix = line[:match.start()]

    if (
        len(numbers) == 3
        and match.group(1) in note_ids
        and investment_pattern.match(prefix)
    ):
        return numbers[1:]

    return numbers


tests = [
    (263, "17,56,500 INR 10 TRIL", ["3", "3"]),
    (263, "93,34,600 INR 10 TRIL", ["14", "14"]),
    (264, "16,48,90,800 INR 10 TRIL", ["249", "249"]),
    (264, "87,67,24,500 INR 10 TRIL", ["1,327", "1,327"]),
]

for index, (page, prefix, expected) in enumerate(tests, 1):
    text = reader.pages[page - 1].extract_text() or ""

    row = next(
        line.strip()
        for line in text.splitlines()
        if line.strip().startswith(prefix)
    )

    actual = extract_values(row)

    assert actual == expected, (
        f"Test {index}: expected {expected}, got {actual}"
    )

    print(f"PASS Test {index}: {actual}")

negative_tests = [
    ("Revenue 1  20  30", ["1", "20", "30"]),
    ("Total assets 2  100  200", ["2", "100", "200"]),
    ("S tand al one F i nanci al S tatem ents 2 9 3", ["2", "9", "3"]),
]

for index, (row, expected) in enumerate(negative_tests, 5):
    actual = extract_values(row)

    assert actual == expected, (
        f"Test {index}: expected {expected}, got {actual}"
    )

    print(f"PASS Test {index}: {actual}")

print("All 7 footnote safeguard tests passed.")
