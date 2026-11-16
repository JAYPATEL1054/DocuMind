from pypdf import PdfReader

reader = PdfReader("data/tcs_annual_report_2025_26.pdf")
print(len(reader.pages))

full_text = ""

for page in reader.pages:
    full_text += page.extract_text()

print(len(full_text))
print(full_text[50000:50500])