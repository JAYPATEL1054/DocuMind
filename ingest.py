import re
from pypdf import PdfReader
import pdfplumber
import chromadb
from langchain_text_splitters import RecursiveCharacterTextSplitter
from sentence_transformers import SentenceTransformer


def clean_text(text):
    return re.sub(r'\b(?!A |I )([A-Z]) ([a-z]+)', r'\1\2', text)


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


documents = {
    "data/tcs_annual_report_2025_26.pdf": "TCS",
    "data/infosys-ar-26.pdf": "Infosys",
    "data/RIL-Integrated-Annual-Report-2025-26.pdf": "Reliance Industries",
    "data/HDFC_Bank_IR26.pdf": "HDFC Bank",
    "data/MSIL_IR_2025-26_HR_updated_1.pdf": "Maruti Suzuki",
}

splitter = RecursiveCharacterTextSplitter(
    chunk_size=1000,
    chunk_overlap=200,
)

model = SentenceTransformer("BAAI/bge-small-en-v1.5")
chroma_client = chromadb.PersistentClient(path="chroma_db")
collection = chroma_client.get_or_create_collection(name="financial_documents")

all_chunks = []

for file_path, company_name in documents.items():
    reader = PdfReader(file_path)
    pdf = pdfplumber.open(file_path)

    for page_number in range(1, len(reader.pages) + 1):
        text_page = reader.pages[page_number - 1]
        table_page = pdf.pages[page_number - 1]

        page_text = text_page.extract_text()
        if page_text:
            page_text = clean_text(page_text)
            page_chunks = splitter.split_text(page_text)
            for chunk in page_chunks:
                all_chunks.append({"text": chunk, "page": page_number, "company": company_name})

        table_sentences = extract_table_sentences(table_page, page_number)
        for sentence in table_sentences:
            sentence["company"] = company_name
        all_chunks.extend(table_sentences)

print(len(all_chunks))

texts = [chunk["text"] for chunk in all_chunks]
embeddings = model.encode(texts, show_progress_bar=True)

print(len(embeddings))
print(len(embeddings[0]))

ids = [str(i) for i in range(len(all_chunks))]
metadatas = [{"page": chunk["page"], "company": chunk["company"]} for chunk in all_chunks]
embeddings_list = embeddings.tolist()

batch_size = 4000

for start in range(0, len(all_chunks), batch_size):
    end = start + batch_size
    collection.add(
        ids=ids[start:end],
        documents=texts[start:end],
        embeddings=embeddings_list[start:end],
        metadatas=metadatas[start:end],
    )

print(collection.count())