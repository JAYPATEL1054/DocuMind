import chromadb
from sentence_transformers import SentenceTransformer

model = SentenceTransformer("BAAI/bge-small-en-v1.5")
chroma_client = chromadb.PersistentClient(path="chroma_db")
collection = chroma_client.get_or_create_collection(name="financial_documents")

question = "What was Infosys's revenue in FY2026?"
question_embedding = model.encode(question)

results = collection.query(
    query_embeddings=[question_embedding.tolist()],
    n_results=5,
)

for text, metadata in zip(results["documents"][0], results["metadatas"][0]):
    print(f"{metadata['company']} - Page {metadata['page']}: {text}")
    print("---")