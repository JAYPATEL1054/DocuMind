import json
import re
import sys
from rag_engine import keyword_indexes, tokenize

ABBREVIATIONS = {
    "gnpa": "gross non-performing assets",
    "nnpa": "net non-performing assets",
    "npa": "non-performing assets",
    "eps": "earnings per share",
    "dps": "dividend per share",
    "pat": "profit after tax",
    "pbt": "profit before tax",
    "ebitda": "earnings before interest tax depreciation amortisation",
    "roe": "return on equity",
    "roa": "return on assets",
    "nim": "net interest margin",
}


def expansion_words(question):
    extra = []
    for word in re.findall(r"[a-z]+", question.lower()):
        if word in ABBREVIATIONS:
            extra.append(ABBREVIATIONS[word])
    return " ".join(extra)


def normalize(text):
    return re.sub(r"\s+", "", text).replace(",", "").lower()


def target_of(item):
    key_phrase = item.get("key_phrase")
    if key_phrase:
        return normalize(key_phrase)
    match = re.search(r"\d[\d,]*\.?\d*", item["ground_truth"])
    return normalize(match.group(0)) if match else None


def top3(index, question, weight):
    scores = index["bm25"].get_scores(tokenize(question))
    extra = expansion_words(question)
    if extra and weight > 0:
        scores = scores + weight * index["bm25"].get_scores(tokenize(extra))
    return sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)[:3]


def has_fact(index, ids, target):
    return any(target in normalize(index["docs"][i]) for i in ids)


WEIGHTS = [0.0, 0.5, 1.0]

test_path = sys.argv[1] if len(sys.argv) > 1 else "eval/test_set.json"
with open(test_path, encoding="utf-8") as f:
    test_set = json.load(f)

totals = {w: 0 for w in WEIGHTS}
count = 0

for item in test_set:
    target = target_of(item)
    if target is None:
        continue
    index = keyword_indexes[item["company"]]
    hits = {w: has_fact(index, top3(index, item["question"], w), target) for w in WEIGHTS}
    for w, hit in hits.items():
        totals[w] += hit
    count += 1
    print(f"w=0 {hits[0.0]!s:5} | w=0.5 {hits[0.5]!s:5} | w=1 {hits[1.0]!s:5} | {item['question']}")

print()
for w in WEIGHTS:
    print(f"BM25 top-3 contains fact, weight {w}: {totals[w]}/{count}")