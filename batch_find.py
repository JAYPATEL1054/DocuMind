import sys
from pypdf import PdfReader

pdf_paths = {
    "tcs": "data/tcs_annual_report_2025_26.pdf",
    "infosys": "data/infosys-ar-26.pdf",
    "reliance": "data/RIL-Integrated-Annual-Report-2025-26.pdf",
    "hdfc": "data/HDFC_Bank_IR26.pdf",
    "maruti": "data/MSIL_IR_2025-26_HR_updated_1.pdf",
}

queries = []
with open(sys.argv[1], encoding="utf-8") as f:
    for line in f:
        line = line.strip()
        if line and "|" in line:
            company, phrase = line.split("|", 1)
            queries.append((company.strip().lower(), " ".join(phrase.lower().split())))

needed = set(company for company, phrase in queries)
page_texts = {}
for company in needed:
    reader = PdfReader(pdf_paths[company])
    page_texts[company] = [" ".join((p.extract_text() or "").split()) for p in reader.pages]
    print(f"Loaded {company}: {len(page_texts[company])} pages")

for company, phrase in queries:
    print()
    print(f"=== {company} | {phrase} ===")
    hits = 0
    for i, text in enumerate(page_texts[company], start=1):
        position = text.lower().find(phrase)
        if position != -1:
            start = max(0, position - 60)
            print(f"  Page {i}: ...{text[start:position + 140]}...")
            hits += 1
            if hits >= 5:
                break
    if hits == 0:
        print("  no hits")