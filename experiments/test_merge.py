import json
import re
import sys
from rag_engine import keyword_indexes, keyword_top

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


def expand(question):
    extra = []
    for word in re.findall(r"[a-z]+", question.lower()):
        if word in ABBREVIATIONS:
            extra.append(ABBREVIATIONS[word])
    if extra:
        return question + " " + " ".join(extra)
    return question


def normalize(text):
    return re.sub(r"\s+", "", text).replace(",", "").lower()


def target_of(item):
    key_phrase = item.get("key_phrase")
    if key_phrase:
        return normalize(key_phrase)
    match = re.search(r"\d[\d,]*\.?\d*", item["ground_truth"])
    return normalize(match.group(0)) if match else None


def merge(first, second, how_many):
    merged = []
    for a, b in zip(first, second):
        for i in (a, b):
            if i not in merged:
                merged.append(i)
    return merged[:how_many]


def has_fact(index, ids, target):
    return any(target in normalize(index["docs"][i]) for i in ids)


test_path = sys.argv[1] if len(sys.argv) > 1 else "eval/test_set.json"
with open(test_path, encoding="utf-8") as f:
    test_set = json.load(f)

totals = {"original": 0, "expanded": 0, "merged": 0}
count = 0

for item in test_set:
    target = target_of(item)
    if target is None:
        continue
    index = keyword_indexes[item["company"]]
    original_ids = keyword_top(index, item["question"], 3)
    expanded_ids = keyword_top(index, expand(item["question"]), 3)
    merged_ids = merge(original_ids, expanded_ids, 3)

    results = {
        "original": has_fact(index, original_ids, target),
        "expanded": has_fact(index, expanded_ids, target),
        "merged": has_fact(index, merged_ids, target),
    }
    for name, hit in results.items():
        totals[name] += hit
    count += 1
    print(f"orig {results['original']!s:5} | exp {results['expanded']!s:5} | merged {results['merged']!s:5} | {item['question']}")

print()
for name, value in totals.items():
    print(f"BM25 top-3 contains fact, {name}: {value}/{count}")