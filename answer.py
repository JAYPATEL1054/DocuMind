import os
from dotenv import load_dotenv
from groq import Groq
import chromadb
from sentence_transformers import SentenceTransformer
import re

def clean_currency(text):
    text = re.sub(r'\bH(\d)', r'₹\1', text)
    text = re.sub(r'\bHcrore\b', 'crore', text)
    return text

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

def extract_number(text, label_keyword):
    pattern = re.compile(
        rf'{re.escape(label_keyword)}.*?([\d,]+)\s*(crore|lakh|thousand|million|billion)',
        re.IGNORECASE
    )
    match = pattern.search(text)
    if match:
        number_str = match.group(1).replace(",", "")
        unit = match.group(2).lower()
        return int(number_str), unit
    return None, None


def compare_revenue(company_a, number_a, unit_a, company_b, number_b, unit_b):
    if unit_a != unit_b:
        return f"Cannot directly compare: {company_a} is in {unit_a}, {company_b} is in {unit_b}."
    if number_a > number_b:
        difference = number_a - number_b
        percent = round((difference / number_b) * 100, 1)
        return f"{company_a}'s revenue ({number_a} {unit_a}) is higher than {company_b}'s revenue ({number_b} {unit_b}) by {difference} {unit_a}, a difference of {percent}%."
    elif number_b > number_a:
        difference = number_b - number_a
        percent = round((difference / number_a) * 100, 1)
        return f"{company_b}'s revenue ({number_b} {unit_b}) is higher than {company_a}'s revenue ({number_a} {unit_a}) by {difference} {unit_a}, a difference of {percent}%."
    else:
        return f"{company_a} and {company_b} reported the same revenue."
    
question = "Compare the FY2026 revenue of TCS and Infosys."
question_embedding = model.encode(question)

mentioned_companies = find_mentioned_companies(question, company_names)

calculator_result = None

if len(mentioned_companies) == 2 and "revenue" in question.lower():
    company_numbers = {}

    for company in mentioned_companies:
        company_results = collection.query(
            query_embeddings=[question_embedding.tolist()],
            n_results=15,
            where={"company": company},
        )
        for text in company_results["documents"][0]:
            cleaned = clean_currency(text)
            number, unit = extract_number(cleaned, "Revenue from operations")
            if number:
                company_numbers[company] = (number, unit)
                break

    if len(company_numbers) == 2:
        company_a, company_b = mentioned_companies
        number_a, unit_a = company_numbers[company_a]
        number_b, unit_b = company_numbers[company_b]
        calculator_result = compare_revenue(company_a, number_a, unit_a, company_b, number_b, unit_b)
        
chunks = []
pages = []

if mentioned_companies:
    for company in mentioned_companies:
        company_results = collection.query(
            query_embeddings=[question_embedding.tolist()],
            n_results=15,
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

labeled_chunks = [f"[Page {page['page']}] {clean_currency(text)}" for text, page in zip(chunks, pages)]
context = "\n\n".join(labeled_chunks)

if calculator_result:
    prompt = f"""Use the following verified calculation and context to answer the question. The calculation below has already been computed correctly — repeat it exactly, do not recalculate or second-guess it.

Verified calculation: {calculator_result}

Context:
{context}

Question: {question}"""
else:
    prompt = f"""Use the following context to answer the question. Each piece of context starts with its page number in brackets, like [Page 58]. When you use a fact, mention which page it came from. If the answer isn't in the context, say you don't know.

Report numbers exactly as they appear in the context. Do not convert units (do not turn crore into trillion, lakh, or any other unit) — copy the number and its original unit exactly.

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