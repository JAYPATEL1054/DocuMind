
import re
from pypdf import PdfReader
from table_utils import clean_text

YEAR = re.compile(r"\b(?:FY\s*)?(?:19|20)\d{2}\b", re.IGNORECASE)

PAGES = [
    ("data/infosys-ar-26.pdf", 216),
    ("data/infosys-ar-26.pdf", 285),
]

for pdf_path, page_number in PAGES:
    reader = PdfReader(pdf_path)
    text = clean_text(reader.pages[page_number - 1].extract_text() or "")
    lines = [line.strip() for line in text.splitlines()]

    header = None

    for index in range(len(lines) - 1):
        line = lines[index]
        next_line = lines[index + 1]

        if (
            re.search(r"\bParticulars\b", line, re.IGNORECASE)
            and re.search(r"\bNote\b", line, re.IGNORECASE)
            and len(YEAR.findall(next_line)) == 2
            and not YEAR.sub("", next_line).strip()
        ):
            header = line + " " + next_line
            break

    assert header is not None, f"Header not found on page {page_number}"

    print(f"PASS page {page_number}: {header}")

print("Multiline header tests passed.")
