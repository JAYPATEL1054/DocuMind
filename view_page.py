import sys
from pypdf import PdfReader

pdf_path = sys.argv[1]
page_number = int(sys.argv[2])
length = int(sys.argv[3]) if len(sys.argv) > 3 else 800

reader = PdfReader(pdf_path)
raw_text = reader.pages[page_number - 1].extract_text() or ""
text = " ".join(raw_text.split())
print(text[:length])