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


def extract_number(all_texts, concept_phrases, minimum_value=1000):
    for phrase in concept_phrases:
        pattern = re.compile(
            rf'^.*\b{re.escape(phrase)}\b.*?:\s*(\d[\d,]*\.?\d*)\s*(crore|lakh|thousand|million|billion|unspecified unit)',
            re.IGNORECASE
        )
        for text in all_texts:
            match = pattern.match(text)
            if match:
                number_str = match.group(1).replace(",", "")
                unit = match.group(2).lower()
                number = float(number_str)
                if unit == "unspecified unit":
                    unit = "crore"
                if number >= minimum_value:
                    return number, unit
    return None, None


def convert_to_common_unit(number, unit):
    conversion_to_crore = {
        "crore": 1,
        "million": 0.1,
        "lakh": 0.01,
        "thousand": 0.00001,
        "billion": 100,
    }
    return number * conversion_to_crore[unit]


def compare_revenue(company_a, number_a, unit_a, company_b, number_b, unit_b):
    value_a = convert_to_common_unit(number_a, unit_a)
    value_b = convert_to_common_unit(number_b, unit_b)

    if value_a > value_b:
        difference = round(value_a - value_b, 1)
        percent = round((difference / value_b) * 100, 1)
        return f"{company_a}'s revenue (₹{round(value_a, 1)} crore) is higher than {company_b}'s revenue (₹{round(value_b, 1)} crore) by ₹{difference} crore, a difference of {percent}%."
    elif value_b > value_a:
        difference = round(value_b - value_a, 1)
        percent = round((difference / value_a) * 100, 1)
        return f"{company_b}'s revenue (₹{round(value_b, 1)} crore) is higher than {company_a}'s revenue (₹{round(value_a, 1)} crore) by ₹{difference} crore, a difference of {percent}%."
    else:
        return f"{company_a} and {company_b} reported the same revenue."


company_aliases = {
    "TCS": ["tcs"],
    "Infosys": ["infosys", "infy"],
    "Reliance Industries": ["reliance", "ril"],
    "HDFC Bank": ["hdfc"],
    "Maruti Suzuki": ["maruti", "msil"],
}


def find_mentioned_companies(question, company_aliases):
    mentioned = []
    question_lower = question.lower()
    for company, aliases in company_aliases.items():
        for alias in aliases:
            if alias in question_lower:
                mentioned.append(company)
                break
    return mentioned


REVENUE_CONCEPT_PHRASES = [
    "revenue from operations",
    "total income",
    "interest earned",
    "net sales",
    "value of sales",
]
CALCULATOR_QUERY = "revenue from operations total income FY2026"


load_dotenv()

groq_client = Groq(api_key=os.getenv("GROQ_API_KEY"))
model = SentenceTransformer("BAAI/bge-small-en-v1.5")
chroma_client = chromadb.PersistentClient(path="chroma_db")
collection = chroma_client.get_or_create_collection(name="financial_documents")

question = "Compare the FY2026 revenue of TCS and Infosys."
question_embedding = model.encode(question)

mentioned_companies = find_mentioned_companies(question, company_aliases)

calculator_result = None

if len(mentioned_companies) == 2 and "revenue" in question.lower():
    company_numbers = {}
    calculator_query_embedding = model.encode(CALCULATOR_QUERY)

    for company in mentioned_companies:
        company_results = collection.query(
            query_embeddings=[calculator_query_embedding.tolist()],
            n_results=15,
            where={"company": company},
        )

        cleaned_texts = [clean_currency(text) for text in company_results["documents"][0]]
        number, unit = extract_number(cleaned_texts, REVENUE_CONCEPT_PHRASES)
        if number:
            company_numbers[company] = (number, unit)

    if len(company_numbers) == 2:
        company_a, company_b = mentioned_companies
        number_a, unit_a = company_numbers[company_a]
        number_b, unit_b = company_numbers[company_b]
        calculator_result = compare_revenue(company_a, number_a, unit_a, company_b, number_b, unit_b)
        print("Calculator result:", calculator_result)
    else:
        print("Companies with numbers found:", list(company_numbers.keys()))

chunks = []
pages = []

if mentioned_companies:
    for company in mentioned_companies:
        company_results = collection.query(
            query_embeddings=[question_embedding.tolist()],
            n_results=5,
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