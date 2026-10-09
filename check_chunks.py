import sys
from rag_engine import collection

company = sys.argv[1]
page = int(sys.argv[2])

data = collection.get(
    where={"$and": [{"company": company}, {"page": page}]},
    include=["documents"],
)

for doc in data["documents"]:
    print(f"[{len(doc)} chars] {' '.join(doc.split())[:500]}")
    print()

print("Chunks on this page:", len(data["documents"]))