import json
import re
from rank_bm25 import BM25Okapi
from rag_engine import collection


def normalize(text):
    return re.sub(r"\s+", "", text).replace(",", "").lower()


def tokenize(text):
    return re.findall(r"[a-z0-9]+(?:[.,][a-z0-9]+)*", text.lower())


def get_target(item):
    if item.get("key_phrase"):
        return normalize(item["key_phrase"])
    match = re.search(r"\d[\d,]*\.?\d*", item["ground_truth"])
    return normalize(match.group(0))


with open("eval/test_set.json", encoding="utf-8") as f:
    test_set = json.load(f)

indexes = {}

for item in test_set:
    company = item["company"]
    if company not in indexes:
        data = collection.get(where={"company": company}, include=["documents", "metadatas"])
        docs = data["documents"]
        metas = data["metadatas"]
        bm25 = BM25Okapi([tokenize(d) for d in docs])
        indexes[company] = (docs, metas, bm25)
        print(f"Built BM25 index for {company}: {len(docs)} chunks")

    docs, metas, bm25 = indexes[company]
    target = get_target(item)

    scores = bm25.get_scores(tokenize(item["question"]))
    ranked = sorted(range(len(docs)), key=lambda i: scores[i], reverse=True)[:50]

    rank = None
    for position, i in enumerate(ranked, start=1):
        if target in normalize(docs[i]):
            rank = position
            break

    top_pages = [metas[i]["page"] for i in ranked[:5]]
    print(f"BM25 rank: {str(rank):5} | top5 pages: {top_pages} | {item['question']}")