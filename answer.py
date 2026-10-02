import os
from dotenv import load_dotenv
from groq import Groq
import chromadb
from sentence_transformers import SentenceTransformer

load_dotenv()

groq_client = Groq(api_key=os.getenv("GROQ_API_KEY"))
model = SentenceTransformer("BAAI/bge-small-en-v1.5")
chroma_client = chromadb.PersistentClient(path="chroma_db")
collection = chroma_client.get_or_create_collection(name="financial_documents")

company_names = ["TCS", "Infosys", "Reliance Industries", "HDFC Bank", "Maruti Suzuki"]

def find_mentioned_companies(question, company_names):
    mentioned = []
    for name in company_names:
        if name.lower() in question.lower():
            mentioned.append(name)
    return mentioned

question = "Compare the FY2026 revenue of TCS and Infosys."
question_embedding = model.encode(question)

mentioned_companies = find_mentioned_companies(question, company_names)

chunks = []
pages = []

if mentioned_companies:
    for company in mentioned_companies:
        company_results = collection.query(
            query_embeddings=[question_embedding.tolist()],
            n_results=3,
            where={"company": company},
        )
        chunks.extend(company_results["documents"][0])
        pages.extend(company_results["metadatas"][0])
else:
    results = collection.query(
        query_embeddings=[question_embedding.tolist()],
        n_results=5,
    )
    chunks = results["documents"][0]
    pages = results["metadatas"][0]
    
for text, page in zip(chunks, pages):
    print(f"{page['company']} - Page {page['page']}")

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