import sys
import json
import re
from rag_engine import retrieve, collection


def normalize(text):
    return re.sub(r"\s+", "", text).replace(",", "").lower()


def flat(text, length):
    return " ".join(text.split())[:length]


def get_target(item):
    if item.get("key_phrase"):
        return normalize(item["key_phrase"])
    match = re.search(r"\d[\d,]*\.?\d*", item["ground_truth"])
    return normalize(match.group(0))


test_path = sys.argv[1] if len(sys.argv) > 1 else "eval/test_set.json"
with open(test_path, encoding="utf-8") as f:
    test_set = json.load(f)

for item in test_set:
    target = get_target(item)
    chunks, pages = retrieve(item["question"])

    if any(target in normalize(chunk) for chunk in chunks):
        continue

    print("=" * 70)
    print(item["question"])
    print(f"  looking for: {target}")
    print("  TOP 5 RETRIEVED:")
    for chunk, meta in zip(chunks, pages):
        print(f"    [p{meta['page']}] {flat(chunk, 150)}")

    data = collection.get(where={"company": item["company"]}, include=["documents", "metadatas"])
    shown = 0
    print("  STORED CHUNKS THAT CONTAIN THE FACT:")
    for doc, meta in zip(data["documents"], data["metadatas"]):
        if target in normalize(doc):
            print(f"    [p{meta['page']}, {len(doc)} chars] {flat(doc, 350)}")
            shown += 1
            if shown >= 2:
                break