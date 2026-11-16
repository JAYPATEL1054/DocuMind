import sys
from pypdf import PdfReader

pdf_path = sys.argv[1]
page_number = int(sys.argv[2])

reader = PdfReader(pdf_path)
text = reader.pages[page_number - 1].extract_text()

for number, line in enumerate(text.split("\n")[:45], 1):
    print(number, repr(line[:110]))