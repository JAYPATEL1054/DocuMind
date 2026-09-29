from sentence_transformers import SentenceTransformer
from sentence_transformers import util

model = SentenceTransformer("BAAI/bge-small-en-v1.5")

text = "TCS reported revenue of ₹267,021 crore in FY2026."
embedding = model.encode(text)

print(len(embedding))
print(embedding[:5])

text2 = "TCS's total income for the year was ₹267,021 crore."
text3 = "TCS's Mumbai office has over 10,000 employees."

embedding2 = model.encode(text2)
embedding3 = model.encode(text3)


similarity_1_2 = util.cos_sim(embedding, embedding2)
similarity_1_3 = util.cos_sim(embedding, embedding3)

print("Revenue vs Total income:", similarity_1_2)
print("Revenue vs Office location:", similarity_1_3)