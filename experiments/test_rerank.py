import json
import re
import sys
from rank_bm25 import BM25Okapi
from sentence_transformers import CrossEncoder
from rag_engine import collection, model, clean_currency

POOL = 30
RRF_K = 60
RERANKER = sys.argv[1] if len(sys.argv) > 1 else "cross-encoder/ms-marco-MiniLM-L-6-v2"
print("Reranker:", RERANKER)
reranker = CrossEncoder(RERANKER, max_length=512)


def normalize(text):
    return re.sub(r"\s+", "", text).replace(",", "").lower()


def tokenize(text):
    return re.findall(r"[a-z0-9]+(?:[.,][a-z0-9]+)*", text.lower())


def get_target(item):
    if item.get("key_phrase"):
        return normalize(item["key_phrase"])
    match = re.search(r"\d[\d,]*\.?\d*", item["ground_truth"])
    return normalize(match.group(0))


test_path = sys.argv[2] if len(sys.argv) > 2 else "eval/test_set.json"
with open(test_path, encoding="utf-8") as f:
    test_set = json.load(f)

companies = {}
counts = {"hybrid": 0, "rerank": 0}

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

    pairs = [(question, clean_currency(id_to_doc[chunk_id])) for chunk_id in hybrid_ids]
    rerank_scores = reranker.predict(pairs, batch_size=16)
    rerank_order = sorted(range(len(hybrid_ids)), key=lambda i: rerank_scores[i], reverse=True)
    rerank_ids = [hybrid_ids[i] for i in rerank_order]

    def first_rank(id_list):
        for position, chunk_id in enumerate(id_list, start=1):
            if target in normalize(id_to_doc[chunk_id]):
                return position
        return None

    hybrid_rank = first_rank(hybrid_ids)
    rerank_rank = first_rank(rerank_ids)
    if hybrid_rank is not None and hybrid_rank <= 5:
        counts["hybrid"] += 1
    if rerank_rank is not None and rerank_rank <= 5:
        counts["rerank"] += 1

    print(f"pool {len(hybrid_ids):2} | hybrid {str(hybrid_rank):5} | reranked {str(rerank_rank):5} | {question}")

print()
total = len(test_set)
for name, hits in counts.items():
    print(f"{name}: fact in top 5 for {hits}/{total} = {hits / total:.0%}")