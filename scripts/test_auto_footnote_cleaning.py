
import re
from pypdf import PdfReader
from table_utils import clean_investment_footnote_row


reader = PdfReader("data/tcs_annual_report_2025_26.pdf")


def detect_note_ids(page_index):
    note_ids = set()

    for index in (page_index, page_index + 1):
        if index >= len(reader.pages):
            continue

        text = reader.pages[index].extract_text() or ""
        lines = [line.strip() for line in text.splitlines()]

        if "Notes:" not in lines:
            continue

        start = lines.index("Notes:")

        for line in lines[start + 1:]:
            match = re.match(r"^(\d{1,2})\.\s", line)

            if match:
                note_ids.add(match.group(1))

    return note_ids


tests = [
    (263, "17,56,500 INR 10 TRIL", ["3", "3"]),
    (263, "93,34,600 INR 10 TRIL", ["14", "14"]),
    (264, "16,48,90,800 INR 10 TRIL", ["249", "249"]),
    (264, "87,67,24,500 INR 10 TRIL", ["1,327", "1,327"]),
]


for index, (page, prefix, expected) in enumerate(tests, 1):
    page_index = page - 1

    text = reader.pages[page_index].extract_text() or ""

    row = next(
        line.strip()
        for line in text.splitlines()
        if line.strip().startswith(prefix)
    )

    note_ids = detect_note_ids(page_index)

    label, actual = clean_investment_footnote_row(
        row,
        note_ids
    )

    assert actual == expected, (
        f"Test {index}: expected {expected}, got {actual}"
    )

    print(f"PASS Test {index}: {actual}")


print(f"All {len(tests)} automatic footnote tests passed.")
