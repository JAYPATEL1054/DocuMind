import json
import re
from rank_bm25 import BM25Okapi
from rag_engine import collection, model

POOL = 30
RRF_K = 60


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

companies = {}
counts = {"vector": 0, "bm25": 0, "hybrid": 0}

for item in test_set:
    company = item["company"]
    if company not in companies:
        data = collection.get(where={"company": company}, include=["documents"])
        ids = data["ids"]
        docs = data["documents"]
        bm25 = BM25Okapi([tokenize(d) for d in docs])
        companies[company] = (ids, bm25, dict(zip(ids, docs)))
        print(f"Built index for {company}")

    ids, bm25, id_to_doc = companies[company]
    target = get_target(item)
    question = item["question"]

    vector_result = collection.query(
        query_embeddings=[model.encode(question).tolist()],
        n_results=POOL,
        where={"company": company},
    )
    vector_ids = vector_result["ids"][0]

    scores = bm25.get_scores(tokenize(question))
    order = sorted(range(len(ids)), key=lambda i: scores[i], reverse=True)[:POOL]
    bm25_ids = [ids[i] for i in order]

    fused = {}
    for id_list in (vector_ids, bm25_ids):
        for position, chunk_id in enumerate(id_list, start=1):
            fused[chunk_id] = fused.get(chunk_id, 0) + 1 / (RRF_K + position)
    hybrid_ids = sorted(fused, key=fused.get, reverse=True)

    def first_rank(id_list):
        for position, chunk_id in enumerate(id_list, start=1):
            if target in normalize(id_to_doc[chunk_id]):
                return position
        return None

    ranks = {
        "vector": first_rank(vector_ids),
        "bm25": first_rank(bm25_ids),
        "hybrid": first_rank(hybrid_ids),
    }
    for name, rank in ranks.items():
        if rank is not None and rank <= 5:
            counts[name] += 1

    print(f"vector {str(ranks['vector']):5} | bm25 {str(ranks['bm25']):5} | hybrid {str(ranks['hybrid']):5} | {question}")

print()
total = len(test_set)
for name, hits in counts.items():
    print(f"{name}: fact in top 5 for {hits}/{total} = {hits / total:.0%}")