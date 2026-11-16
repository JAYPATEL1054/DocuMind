import sys
from pypdf import PdfReader

pdf_path = sys.argv[1]
page_number = int(sys.argv[2])
phrase = " ".join(sys.argv[3].lower().split())
length = int(sys.argv[4]) if len(sys.argv) > 4 else 800

reader = PdfReader(pdf_path)
raw_text = reader.pages[page_number - 1].extract_text() or ""
text = " ".join(raw_text.split())
position = text.lower().find(phrase)

if position == -1:
    print("Phrase not found on this page.")
else:
    print(text[position:position + length])