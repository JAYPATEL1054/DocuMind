import json
import re
from rag_engine import model, collection


def normalize(text):
    return re.sub(r"\s+", "", text).replace(",", "").lower()


def get_target(item):
    if item.get("key_phrase"):
        return normalize(item["key_phrase"])
    match = re.search(r"\d[\d,]*\.?\d*", item["ground_truth"])
    return normalize(match.group(0))


with open("eval/test_set.json", encoding="utf-8") as f:
    test_set = json.load(f)

stored = {}

for item in test_set:
    company = item["company"]
    target = get_target(item)

    if company not in stored:
        data = collection.get(where={"company": company}, include=["documents", "metadatas"])
        stored[company] = list(zip(data["documents"], data["metadatas"]))

    pages_with_fact = sorted({m["page"] for d, m in stored[company] if target in normalize(d)})

    embedding = model.encode(item["question"]).tolist()
    results = collection.query(query_embeddings=[embedding], n_results=50, where={"company": company})
    docs = results["documents"][0]
    metas = results["metadatas"][0]

    rank = None
    for position, doc in enumerate(docs, start=1):
        if target in normalize(doc):
            rank = position
            break

    print(item["question"])
    print(f"  expected pages: {item['page']}")
    print(f"  pages whose stored chunks contain the fact: {pages_with_fact[:15]}")
    print(f"  rank of first chunk with the fact (out of 50): {rank}")
    print(f"  top 5 pages retrieved: {[m['page'] for m in metas[:5]]}")
    print()