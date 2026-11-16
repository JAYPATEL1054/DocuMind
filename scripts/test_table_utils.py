import sys
from pypdf import PdfReader
from table_utils import clean_text, build_table_sentences

DEFAULT_PAGES = [
    ("data/HDFC_Bank_IR26.pdf", 472),
    ("data/MSIL_IR_2025-26_HR_updated_1.pdf", 33),
    ("data/tcs_annual_report_2025_26.pdf", 70),
]

if len(sys.argv) == 3:
    pages = [(sys.argv[1], int(sys.argv[2]))]
else:
    pages = DEFAULT_PAGES

for pdf_path, page_number in pages:
    reader = PdfReader(pdf_path)
    text = clean_text(reader.pages[page_number - 1].extract_text() or "")
    sentences = build_table_sentences(text, page_number)
    print("=" * 70)
    print(pdf_path, "page", page_number, "->", len(sentences), "sentences")
    for sentence in sentences[:40]:
        print(" -", sentence["text"])