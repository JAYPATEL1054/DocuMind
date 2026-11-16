import sys
from pypdf import PdfReader

pdf_path = sys.argv[1]
phrase = " ".join(sys.argv[2].lower().split())

reader = PdfReader(pdf_path)
hits = 0

for page_number in range(1, len(reader.pages) + 1):
    raw_text = reader.pages[page_number - 1].extract_text() or ""
    text = " ".join(raw_text.split())
    position = text.lower().find(phrase)
    if position != -1:
        start = max(0, position - 80)
        snippet = text[start:position + 120]
        print(f"Page {page_number}: ...{snippet}...")
        print()
        hits += 1
        if hits >= 10:
            break

print(f"Hits shown: {hits}")