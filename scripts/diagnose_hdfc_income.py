
import json
import re
import chromadb


def normalize(text):
    return re.sub(r"\s+", "", text).replace(",", "").lower()


with open("eval/test_set.json", encoding="utf-8") as file:
    tests = json.load(file)

item = next(
    test for test in tests
    if "HDFC Bank" in test["question"]
    and "total income" in test["question"].lower()
)

target = item.get("key_phrase")

if not target:
    match = re.search(r"\d[\d,]*\.?\d*", item["ground_truth"])
    if not match:
        raise ValueError("No expected numerical fact found")
    target = match.group(0)

client = chromadb.PersistentClient(path="chroma_db")

print("Question:", item["question"])
print("Expected evidence:", target)
print("Expected page:", item.get("page"))

for name in ("financial_documents", "financial_documents_candidate"):
    collection = client.get_collection(name=name)

    data = collection.get(
        where={"company": "HDFC Bank"},
        include=["documents", "metadatas"],
    )

    matches = [
        (document, metadata)
        for document, metadata in zip(
            data["documents"],
            data["metadatas"],
        )
        if normalize(target) in normalize(document)
    ]

    print(f"\nCollection: {name}")
    print("HDFC records:", len(data["ids"]))
    print("Matching records:", len(matches))

    for document, metadata in matches[:3]:
        print("Page:", metadata["page"])
        print("Text:", document[:200])


print("\nPASS: Both collections inspected without modification")
