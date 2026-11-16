from rag_engine import collection, model, CALCULATOR_QUERY, clean_currency, extract_number, REVENUE_CONCEPT_PHRASES

embedding = model.encode(CALCULATOR_QUERY).tolist()
results = collection.query(
    query_embeddings=[embedding],
    n_results=100,
    where={"company": "HDFC Bank"},
)
docs = results["documents"][0]
metas = results["metadatas"][0]

for rank, (doc, meta) in enumerate(zip(docs, metas), 1):
    flag = "<-- CONSOLIDATED" if "495,462.81" in doc else ""
    if rank <= 15 or flag:
        print(rank, "p" + str(meta["page"]), clean_currency(doc)[:110].replace("\n", " "), flag)

cleaned = [clean_currency(d) for d in docs[:15]]
number, unit = extract_number(cleaned, REVENUE_CONCEPT_PHRASES)
print("Calculator picks:", number, unit)