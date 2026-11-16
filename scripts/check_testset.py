import json

with open("eval/test_set.json", encoding="utf-8") as f:
    test_set = json.load(f)

print("Total questions:", len(test_set))

for i, item in enumerate(test_set, start=1):
    problems = []
    if "FILL" in item.get("question", "") or item.get("ground_truth") == "FILL":
        problems.append("still has FILL")
    for field in ("question", "ground_truth", "company"):
        if field not in item:
            problems.append(f"missing {field}")
    if problems:
        print(f"#{i}: {', '.join(problems)} -> {item.get('question', '?')}")

print("Check finished.")