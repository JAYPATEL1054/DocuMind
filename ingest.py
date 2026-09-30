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


reader = PdfReader("data/tcs_annual_report_2025_26.pdf")
pdf = pdfplumber.open("data/tcs_annual_report_2025_26.pdf")

splitter = RecursiveCharacterTextSplitter(
    chunk_size=1000,
    chunk_overlap=200,
)

model = SentenceTransformer("BAAI/bge-small-en-v1.5")
chroma_client = chromadb.PersistentClient(path="chroma_db")
collection = chroma_client.get_or_create_collection(name="tcs_annual_report")

all_chunks = []

for page_number in range(1, len(reader.pages) + 1):
    text_page = reader.pages[page_number - 1]
    table_page = pdf.pages[page_number - 1]

    page_text = text_page.extract_text()
    if page_text:
        page_text = clean_text(page_text)
        page_chunks = splitter.split_text(page_text)
        for chunk in page_chunks:
            all_chunks.append({"text": chunk, "page": page_number})

    table_sentences = extract_table_sentences(table_page, page_number)
    all_chunks.extend(table_sentences)

print(len(all_chunks))

texts = [chunk["text"] for chunk in all_chunks]
embeddings = model.encode(texts, show_progress_bar=True)

print(len(embeddings))
print(len(embeddings[0]))

ids = [str(i) for i in range(len(all_chunks))]
metadatas = [{"page": chunk["page"]} for chunk in all_chunks]

collection.add(
    ids=ids,
    documents=texts,
    embeddings=embeddings.tolist(),
    metadatas=metadatas,
)

print(collection.count())