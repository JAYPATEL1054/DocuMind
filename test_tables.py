import pdfplumber


def extract_table_sentences(page, page_number):
    sentences = []
    tables = page.extract_tables()
    for table in tables:
        headers = table[0]
        if len(headers) < 4 or headers[2] is None or headers[3] is None:
            continue
        period_now = headers[2].replace("\n", " ")
        period_before = headers[3].replace("\n", " ")
        for row in table[1:]:
            label = row[0]
            value_now = row[2]
            value_before = row[3]
            if value_now and value_before:
                sentence = f"{label}: {value_now} crore ({period_now}), {value_before} crore ({period_before})"
                sentences.append({"text": sentence, "page": page_number})
    return sentences


pdf = pdfplumber.open("data/tcs_annual_report_2025_26.pdf")

all_table_sentences = []

for page_number, page in enumerate(pdf.pages, start=1):
    sentences = extract_table_sentences(page, page_number)
    if sentences:
        all_table_sentences.extend(sentences)
                
print(len(all_table_sentences)) 
print(all_table_sentences[0])