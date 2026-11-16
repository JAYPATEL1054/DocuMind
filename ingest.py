
import argparse
import hashlib
import re

from pypdf import PdfReader
from langchain_text_splitters import RecursiveCharacterTextSplitter
from table_utils import clean_text, build_table_sentences


DOCUMENTS = {
    "TCS": "data/tcs_annual_report_2025_26.pdf",
    "Infosys": "data/infosys-ar-26.pdf",
    "Reliance Industries": "data/RIL-Integrated-Annual-Report-2025-26.pdf",
    "HDFC Bank": "data/HDFC_Bank_IR26.pdf",
    "Maruti Suzuki": "data/MSIL_IR_2025-26_HR_updated_1.pdf",
}

SMOKE_PAGES = {
    "TCS": 263,
    "Infosys": 216,
    "Reliance Industries": 21,
    "HDFC Bank": 407,
    "Maruti Suzuki": 215,
}

COLLECTION_NAME = "financial_documents_candidate"
BATCH_SIZE = 64


def get_splitter():
    return RecursiveCharacterTextSplitter(
        chunk_size=1000,
        chunk_overlap=200,
    )


def find_footnote_ids(reader, page_index, page_text):
    if not re.search(
        r"\bInvestment in subsidiaries\b",
        page_text,
        re.IGNORECASE,
    ):
        return set()

    note_ids = set()

    for index in (page_index, page_index + 1):
        if index >= len(reader.pages):
            continue

        text = reader.pages[index].extract_text() or ""

        if not re.search(
            r"\bInvestment in subsidiaries\b",
            text,
            re.IGNORECASE,
        ):
            continue

        match = re.search(
            r"(?m)^[ \t]*Notes:[ \t]*$",
            text,
        )

        if not match:
            continue

        note_ids.update(
            re.findall(
                r"(?m)^[ \t]*(\d{1,2})\.[ \t]+",
                text[match.end():],
            )
        )

    return note_ids


def valid_table_sentence(sentence):
    if "unspecified unit" in sentence:
        return False

    if len(sentence) > 500:
        return False

    if re.search(
        r"\d+(?:\.\d+)?%\s+"
        r"(?:crore|lakh|thousand|million|billion)\b",
        sentence,
        re.IGNORECASE,
    ):
        return False

    return True


def process_page(reader, page_index, company, splitter):
    page_number = page_index + 1
    raw_text = reader.pages[page_index].extract_text() or ""

    if not raw_text.strip():
        return []

    page_text = clean_text(raw_text)
    records = []

    for chunk in splitter.split_text(page_text):
        records.append({
            "text": chunk,
            "page": page_number,
            "company": company,
            "kind": "text",
        })

    note_ids = find_footnote_ids(
        reader,
        page_index,
        raw_text,
    )

    table_sentences = build_table_sentences(
        page_text,
        page_number,
        note_ids=note_ids,
    )

    for sentence in table_sentences:
        if not valid_table_sentence(sentence["text"]):
            continue

        records.append({
            "text": sentence["text"],
            "page": page_number,
            "company": company,
            "kind": "table",
        })

    return records


def smoke_test():
    splitter = get_splitter()

    for company, path in DOCUMENTS.items():
        reader = PdfReader(path)
        page_number = SMOKE_PAGES[company]

        records = process_page(
            reader,
            page_number - 1,
            company,
            splitter,
        )

        text_records = [
            record for record in records
            if record["kind"] == "text"
        ]

        table_records = [
            record for record in records
            if record["kind"] == "table"
        ]

        print(f"\n{company} | page {page_number}")
        print(f"Text chunks: {len(text_records)}")
        print(f"Table sentences: {len(table_records)}")

        for record in table_records[:3]:
            print(" -", record["text"][:220])

    print("\nPASS: Common pipeline smoke test completed")
    print("No embeddings generated")
    print("No database changes made")


def make_id(record):
    key = (
        f"{record['company']}|"
        f"{record['page']}|"
        f"{record['kind']}|"
        f"{record['text']}"
    )

    return hashlib.sha256(
        key.encode("utf-8")
    ).hexdigest()



def store_batch(records, model, collection):
    unique_records = {}

    for record in records:
        record_id = make_id(record)
        unique_records[record_id] = record

    ids = list(unique_records.keys())
    records = list(unique_records.values())

    texts = [record["text"] for record in records]

    embeddings = model.encode(
        texts,
        batch_size=16,
        show_progress_bar=False,
    ).tolist()

    metadatas = [
        {
            "company": record["company"],
            "page": record["page"],
            "kind": record["kind"],
        }
        for record in records
    ]

    collection.upsert(
        ids=ids,
        documents=texts,
        embeddings=embeddings,
        metadatas=metadatas,
    )



def rebuild_candidate():
    import chromadb
    from sentence_transformers import SentenceTransformer

    client = chromadb.PersistentClient(path="chroma_db")
    collection = client.get_or_create_collection(
        name=COLLECTION_NAME
    )

    if collection.count() != 0:
        raise RuntimeError(
            "Candidate collection is not empty. "
            "Do not rebuild over an existing candidate."
        )

    splitter = get_splitter()
    model = SentenceTransformer("BAAI/bge-small-en-v1.5")
    pending = []

    for company, path in DOCUMENTS.items():
        reader = PdfReader(path)

        for page_index in range(len(reader.pages)):
            records = process_page(
                reader,
                page_index,
                company,
                splitter,
            )

            pending.extend(records)

            while len(pending) >= BATCH_SIZE:
                batch = pending[:BATCH_SIZE]
                store_batch(batch, model, collection)
                del pending[:BATCH_SIZE]

        print(f"Processed: {company}")

    if pending:
        store_batch(pending, model, collection)

    print(f"Candidate collection: {COLLECTION_NAME}")
    print(f"Stored records: {collection.count()}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--smoke", action="store_true")
    parser.add_argument("--rebuild", action="store_true")
    args = parser.parse_args()

    if args.rebuild:
        rebuild_candidate()
    else:
        smoke_test()


if __name__ == "__main__":
    main()
