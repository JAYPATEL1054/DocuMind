import os
from dotenv import load_dotenv
from groq import Groq
import chromadb
from sentence_transformers import SentenceTransformer

load_dotenv()

groq_client = Groq(api_key=os.getenv("GROQ_API_KEY"))
model = SentenceTransformer("BAAI/bge-small-en-v1.5")
chroma_client = chromadb.PersistentClient(path="chroma_db")
collection = chroma_client.get_or_create_collection(name="tcs_annual_report")

question = "What was TCS's total revenue in FY2026?"
question_embedding = model.encode(question)

results = collection.query(
    query_embeddings=[question_embedding.tolist()],
    n_results=5,
)

chunks = results["documents"][0]
pages = results["metadatas"][0]

labeled_chunks = [f"[Page {page['page']}] {text}" for text, page in zip(chunks, pages)]
context = "\n\n".join(labeled_chunks)

prompt = f"""Use the following context to answer the question. Each piece of context starts with its page number in brackets, like [Page 58]. When you use a fact, mention which page it came from. If the answer isn't in the context, say you don't know.

Context:
{context}

Question: {question}"""

response = groq_client.chat.completions.create(
    model="openai/gpt-oss-20b",
    messages=[
        {"role": "user", "content": prompt}
    ]
)

print(response.choices[0].message.content)