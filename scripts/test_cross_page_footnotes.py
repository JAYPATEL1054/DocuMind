
import re
from pypdf import PdfReader
from table_utils import split_row

reader = PdfReader(
    "data/tcs_annual_report_2025_26.pdf"
)

notes_text = reader.pages[263].extract_text() or ""
notes_lines = [line.strip() for line in notes_text.splitlines()]

start = notes_lines.index("Notes:")

note_ids = set()

for line in notes_lines[start + 1:]:
    match = re.match(r"^(\d{1,2})\.\s", line)
    if match:
        note_ids.add(match.group(1))


def extract_values(row, year_columns):
    label, numbers = split_row(row)

    if (
        len(numbers) == year_columns + 1
        and numbers[0] in note_ids
    ):
        numbers = numbers[1:]

    return numbers


tests = [
    (
        263,
        "17,56,500 INR 10 TRIL Bengaluru Real Estate Five Limited",
        ["3", "3"]
    ),
    (
        263,
        "93,34,600 INR 10 TRIL Bengaluru Real Estate Six Limited",
        ["14", "14"]
    ),
    (
        264,
        "16,48,90,800 INR 10 TRIL Bengaluru Real Estate Five Limited",
        ["249", "249"]
    )
]

for page, prefix, expected in tests:
    text = reader.pages[page - 1].extract_text() or ""
    row = next(
        line.strip()
        for line in text.splitlines()
        if line.strip().startswith(prefix)
    )

    actual = extract_values(row, 2)

    assert actual == expected, (
        f"Page {page}: expected {expected}, got {actual}"
    )

    print(f"PASS page {page}: {actual}")

print("Cross-page footnote tests passed.")
