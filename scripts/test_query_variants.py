
import os
import re

os.environ["DOCUMIND_COLLECTION"] = "financial_documents_candidate"

from rag_engine import keyword_indexes, tokenize


index = keyword_indexes["HDFC Bank"]

queries = [
    "What was HDFC Bank's consolidated total income in FY2026?",
    "consolidated total income",
    "consolidated profit and loss account total income",
    "consolidated total income March 31 2026",
]


def normalize(text):
    return re.sub(r"\s+|,", "", text).lower()


target = normalize("495,462.81")

for question in queries:
    scores = index["bm25"].get_scores(tokenize(question))

    order = sorted(
        range(len(scores)),
        key=lambda i: scores[i],
        reverse=True,
    )

    matching_ranks = [
        rank
        for rank, i in enumerate(order, 1)
        if target in normalize(index["docs"][i])
    ]

    print("\nQuery:", question)
    print(
        "Best matching rank:",
        matching_ranks[0] if matching_ranks else "Not found",
    )
    print(
        "Top 5 pages:",
        [index["metas"][i]["page"] for i in order[:5]],
    )

print("\nPASS: Query variants tested")
