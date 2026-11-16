from pypdf import PdfReader
from langchain_text_splitters import RecursiveCharacterTextSplitter

reader = PdfReader("data/tcs_annual_report_2025_26.pdf")

splitter = RecursiveCharacterTextSplitter(
    chunk_size=1000,
    chunk_overlap=200,
)

all_chunks = []

for page_number, page in enumerate(reader.pages, start=1):
    page_text = page.extract_text()
    page_chunks = splitter.split_text(page_text)
    for chunk in page_chunks:
        all_chunks.append({"text": chunk, "page": page_number})

print(len(all_chunks))
print(all_chunks[100])