
import re
from pypdf import PdfReader

reader = PdfReader(
    "data/tcs_annual_report_2025_26.pdf"
)

text = reader.pages[263].extract_text() or ""

lines = [
    line.strip()
    for line in text.splitlines()
]

assert "Notes:" in lines, "Notes section not found"

start = lines.index("Notes:")

note_ids = set()

for line in lines[start + 1:]:
    match = re.match(r"^(\d{1,2})\.\s", line)

    if match:
        note_ids.add(match.group(1))

print("Detected footnote IDs:", sorted(note_ids, key=int))

assert "1" in note_ids, "Footnote 1 not detected"

print("PASS: Footnote 1 identified from the PDF")
