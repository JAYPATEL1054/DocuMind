import sys
import json
import re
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


def get_target(item):
    if item.get("key_phrase"):
        return normalize(item["key_phrase"])
    match = re.search(r"\d[\d,]*\.?\d*", item["ground_truth"])
    return normalize(match.group(0))


def first_rank(index, question, target):
    for position, i in enumerate(keyword_top(index, question, 50), start=1):
        if target in normalize(index["docs"][i]):
            return position
    return None


test_path = sys.argv[1] if len(sys.argv) > 1 else "eval/test_set.json"
with open(test_path, encoding="utf-8") as f:
    test_set = json.load(f)

changed = 0
for item in test_set:
    expanded = expand(item["question"])
    if expanded == item["question"]:
        continue
    changed += 1
    index = keyword_indexes[item["company"]]
    target = get_target(item)
    before = first_rank(index, item["question"], target)
    after = first_rank(index, expanded, target)
    print(f"BM25 rank before: {str(before):5} | after: {str(after):5} | {item['question']}")
    print(f"  expanded to: {expanded}")

print()
print(f"Questions changed by expansion: {changed} of {len(test_set)}")