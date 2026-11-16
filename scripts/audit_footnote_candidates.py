
import re
from pypdf import PdfReader
from table_utils import split_row

reader = PdfReader("data/tcs_annual_report_2025_26.pdf")

notes_text = reader.pages[263].extract_text() or ""
notes_lines = [line.strip() for line in notes_text.splitlines()]

start = notes_lines.index("Notes:")
note_ids = set()

for line in notes_lines[start + 1:]:
    match = re.match(r"^(\d{1,2})\.\s", line)
    if match:
        note_ids.add(match.group(1))

print("Verified note IDs:", sorted(note_ids, key=int))

total = 0

for page_number in (263, 264):
    text = reader.pages[page_number - 1].extract_text() or ""

    for line in text.splitlines():
        label, numbers = split_row(line.strip())

        if len(numbers) == 3 and numbers[0] in note_ids:
            total += 1
            print(f"\nPage {page_number}")
            print("Original:", line.strip())
            print("Candidate values:", numbers[1:])

print(f"\nTotal candidates: {total}")
