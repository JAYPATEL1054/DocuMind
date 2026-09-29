import pdfplumber

pdf = pdfplumber.open("data/tcs_annual_report_2025_26.pdf")

page = pdf.pages[165]
tables = page.extract_tables()

headers = tables[0][0]
period_now = headers[2].replace("\n", " ")
period_before = headers[3].replace("\n", " ")

for row in tables[0][1:]:
    label = row[0]
    value_now = row[2]
    value_before = row[3]
    if value_now and value_before:
        sentence = f"{label}: {value_now} crore ({period_now}), {value_before} crore ({period_before})"
        print(sentence) 