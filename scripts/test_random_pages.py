import random
import sys
from pypdf import PdfReader
from table_utils import clean_text, build_table_sentences

DOCUMENTS = {
    "TCS": "data/tcs_annual_report_2025_26.pdf",
    "Infosys": "data/infosys-ar-26.pdf",
    "Reliance Industries": "data/RIL-Integrated-Annual-Report-2025-26.pdf",
    "HDFC Bank": "data/HDFC_Bank_IR26.pdf",
    "Maruti Suzuki": "data/MSIL_IR_2025-26_HR_updated_1.pdf",
}

seed = int(sys.argv[1]) if len(sys.argv) > 1 else 2026
random.seed(seed)
PAGES_PER_COMPANY = 8
PAGES_TO_SHOW = 3
SENTENCES_PER_PAGE = 4

for company, pdf_path in DOCUMENTS.items():
    reader = PdfReader(pdf_path)
    page_numbers = sorted(random.sample(range(1, len(reader.pages) + 1), PAGES_PER_COMPANY))
    print("=" * 70)
    print(company, "| pages checked:", page_numbers)
    shown = 0
    for page_number in page_numbers:
        text = clean_text(reader.pages[page_number - 1].extract_text() or "")
        sentences = build_table_sentences(text, page_number)
        print(f"  page {page_number}: {len(sentences)} sentences")
        if sentences and shown < PAGES_TO_SHOW:
            shown += 1
            for sentence in sentences[:SENTENCES_PER_PAGE]:
                print("     -", sentence["text"][:230])