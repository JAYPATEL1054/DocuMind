import sys
import json
import re
from rag_engine import retrieve


def normalize(text):
    return re.sub(r"\s+", "", text).replace(",", "").lower()


def fact_in_chunks(item, chunks):
    key_phrase = item.get("key_phrase")
    if key_phrase:
        target = normalize(key_phrase)
    else:
        match = re.search(r"\d[\d,]*\.?\d*", item["ground_truth"])
        if not match:
            return None
        target = normalize(match.group(0))
    return any(target in normalize(chunk) for chunk in chunks)


def page_hit(item, pages):
    expected = item.get("page")
    if not expected:
        return None
    if isinstance(expected, int):
        expected = [expected]
    return any(p["company"] == item["company"] and p["page"] in expected for p in pages)


def label(result):
    if result is None:
        return "n/a"
    return "PASS" if result else "FAIL"


test_path = sys.argv[1] if len(sys.argv) > 1 else "eval/test_set.json"
with open(test_path, encoding="utf-8") as f:
    test_set = json.load(f)

fact_results = []
page_results = []
skipped = 0

for item in test_set:
    if "FILL" in item["question"] or item["ground_truth"] == "FILL":
        skipped += 1
        continue

    chunks, pages = retrieve(item["question"])
    fact = fact_in_chunks(item, chunks)
    page = page_hit(item, pages)

    if fact is not None:
        fact_results.append(fact)
    if page is not None:
        page_results.append(page)

    print(f"fact: {label(fact):4} | page: {label(page):4} | {item['question']}")

print()
print(f"Skipped (not filled in): {skipped}")
if fact_results:
    print(f"Fact retrieval rate: {sum(fact_results)}/{len(fact_results)} = {sum(fact_results) / len(fact_results):.0%}")
if page_results:
    print(f"Page retrieval rate: {sum(page_results)}/{len(page_results)} = {sum(page_results) / len(page_results):.0%}")