import re
from pypdf import PdfReader
import chromadb
from langchain_text_splitters import RecursiveCharacterTextSplitter
from sentence_transformers import SentenceTransformer


def clean_text(text):
    return re.sub(r'\b(?!A |I )([A-Z]) ([a-z]+)', r'\1\2', text)


def detect_unit(text):
    patterns = [
        (r"in\s+\S{0,3}\s*crore", 'crore'),
        (r'\bcrore\b', 'crore'),
        (r"in\s+\S{0,3}\s*lakh", 'lakh'),
        (r'\blakh\b', 'lakh'),
        (r"in\s+\S{0,3}\s*000\b", 'thousand'),
        (r"in\s+\S{0,3}\s*thousand", 'thousand'),
        (r"in\s+\S{0,3}\s*million", 'million'),
        (r"in\s+\S{0,3}\s*billion", 'billion'),
    ]
    for pattern, unit in patterns:
        if re.search(pattern, text, re.IGNORECASE):
            return unit
    return 'unspecified unit'


def extract_table_sentences(text, page_number):
    sentences = []
    unit = detect_unit(text)
    lines = text.split("\n")
    pattern = re.compile(r'^(.*[A-Za-z].*?)\s+\(?-?[\d,]+\.?\d*\)?\s+\(?-?[\d,]+\.?\d*\)?\s*$')

    skip_phrases = ["Annual Report", "Integrated Annual Report", "As at March", "March 31,"]

    for line in lines:
        line = line.strip()
        if any(phrase in line for phrase in skip_phrases):
            continue
        match = pattern.match(line)
        if match:
            all_numbers = re.findall(r'\(?-?[\d,]+\.?\d*\)?', line)
            amount_numbers = [n for n in all_numbers if ',' in n]
            numbers = amount_numbers if len(amount_numbers) >= 2 else all_numbers
            if len(numbers) >= 2:
                label = match.group(1).strip()
                value_now = numbers[0]
                value_before = numbers[1]
                if len(label) > 3:
                    sentence = f"{label}: {value_now} {unit}, {value_before} {unit}"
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

    for page_number in range(1, len(reader.pages) + 1):
        text_page = reader.pages[page_number - 1]

        page_text = text_page.extract_text()
        if page_text:
            page_text = clean_text(page_text)
            page_chunks = splitter.split_text(page_text)
            for chunk in page_chunks:
                all_chunks.append({"text": chunk, "page": page_number, "company": company_name})

            table_sentences = extract_table_sentences(page_text, page_number)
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