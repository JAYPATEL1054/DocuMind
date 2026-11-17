import os
from dotenv import load_dotenv
from groq import Groq
import chromadb
from sentence_transformers import SentenceTransformer
from rank_bm25 import BM25Okapi
import re


def clean_currency(text):
    text = re.sub(r'\bH(\d)', r'₹\1', text)
    text = re.sub(r'\bHcrore\b', 'crore', text)
    return text


def extract_number(all_texts, concept_phrases, minimum_value=1000):
    for phrase in concept_phrases:
        words = phrase.split()
        flexible_phrase = r'\s+'.join(re.escape(word) for word in words)
        pattern = re.compile(
            rf'^.*\b{flexible_phrase}\b.*?:\s*(\d[\d,]*\.?\d*)\s*(crore|lakh|thousand|million|billion|unspecified unit)',
            re.IGNORECASE
        )
        candidates = []
        for text in all_texts:
            match = pattern.match(text)
            if match:
                number_str = match.group(1).replace(",", "")
                unit = match.group(2).lower()
                number = float(number_str)
                if unit != "unspecified unit" and number >= minimum_value:
                    candidates.append((number, unit))
        if candidates:
            if len(set(candidates)) == 1:
                return candidates[0]
            return None, None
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


def compare_revenues(company_numbers):
    converted = {}
    for company, (number, unit) in company_numbers.items():
        converted[company] = round(convert_to_common_unit(number, unit), 1)

    ranked = sorted(converted.items(), key=lambda item: item[1], reverse=True)

    lines = []
    for company, value in ranked:
        lines.append(f"{company}: ₹{value:,.1f} crore")

    highest_company, highest_value = ranked[0]
    comparisons = []
    for company, value in ranked[1:]:
        difference = round(highest_value - value, 1)
        percent = round((difference / value) * 100, 1)
        comparisons.append(f"{highest_company} is higher than {company} by ₹{difference:,.1f} crore ({percent}% more)")

    result = "Ranked FY2026 revenue (highest to lowest):\n" + "\n".join(lines)
    result += "\n\nComparisons:\n" + "\n".join(comparisons)
    return result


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
]
CALCULATOR_QUERY = "revenue from operations total income FY2026"
CALCULATOR_ENABLED = False

N_TOTAL = 12
N_KEYWORD = 16


load_dotenv()

groq_client = Groq(api_key=os.getenv("GROQ_API_KEY"))
model = SentenceTransformer("BAAI/bge-small-en-v1.5")
chroma_client = chromadb.PersistentClient(path="chroma_db")

collection_name = os.getenv(
    "DOCUMIND_COLLECTION",
    "financial_documents"
)

if collection_name not in {
    "financial_documents",
    "financial_documents_candidate",
}:
    raise ValueError(f"Unsupported collection: {collection_name}")

collection = chroma_client.get_collection(name=collection_name)


def tokenize(text):
    return re.findall(r"[a-z0-9]+(?:[.,][a-z0-9]+)*", text.lower())


RETRIEVAL_STOPWORDS = set(
    "what was were did does how many much the a an its in at for of to from as on report reported annual fiscal year fy2026 fy2025 2025 2026 25 26 march 31".split()
)


def simplified_retrieval_query(question, company):
    ignored = RETRIEVAL_STOPWORDS | (set(tokenize(company)) if company else set())
    terms = [term for term in tokenize(question) if term not in ignored]
    return " ".join(terms) if terms else question


def build_keyword_indexes():
    indexes = {}
    all_ids, all_docs, all_metas, all_tokens = [], [], [], []

    for company in company_aliases:
        data = collection.get(where={"company": company}, include=["documents", "metadatas"])
        tokens = [tokenize(doc) for doc in data["documents"]]
        indexes[company] = {
            "ids": data["ids"],
            "docs": data["documents"],
            "metas": data["metadatas"],
            "bm25": BM25Okapi(tokens),
        }
        all_ids.extend(data["ids"])
        all_docs.extend(data["documents"])
        all_metas.extend(data["metadatas"])
        all_tokens.extend(tokens)

    indexes["__all__"] = {
        "ids": all_ids,
        "docs": all_docs,
        "metas": all_metas,
        "bm25": BM25Okapi(all_tokens),
    }
    return indexes


print("Building keyword index...")
keyword_indexes = build_keyword_indexes()
print("Keyword index ready.")


def keyword_top(index, question, how_many):
    scores = index["bm25"].get_scores(tokenize(question))
    return sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)[:how_many]


def retrieve_one(index, company, question, question_embedding):
    simplified = simplified_retrieval_query(question, company)

    remove = {
        "consolidated", "integrated", "financial", "highlights",
        "overview", "annual", "report", "statement", "ten",
        "year", "large", "sales"
    }

    core = [term for term in tokenize(simplified) if term not in remove]

    variants = list(dict.fromkeys([
        " ".join(core),
        " ".join("volumes" if term == "volume" else term for term in core)
    ]))
    variants = [variant for variant in variants if variant]

    primary = [
        index["ids"][i]
        for i in keyword_top(index, simplified, N_KEYWORD)
    ]

    query_args = {
        "query_embeddings": [question_embedding],
        "n_results": N_TOTAL
    }

    if company:
        query_args["where"] = {"company": company}

    vector_results = collection.query(**query_args)
    vector_ids = vector_results["ids"][0]

    baseline = list(dict.fromkeys(primary + vector_ids))[:N_TOTAL]

    lists = {
        "simplified": primary,
        "vector": vector_ids
    }

    for name, variant in zip(("compact", "plural"), variants):
        lists[name] = [
            index["ids"][i]
            for i in keyword_top(index, variant, 10)
        ]

    pool = list(dict.fromkeys(
        baseline + [
            chunk_id
            for name in ("compact", "plural")
            for chunk_id in lists.get(name, [])
        ]
    ))

    weights = {
        "simplified": 1.0,
        "compact": 1.5,
        "plural": 1.5,
        "vector": 0.5
    }

    scores = {chunk_id: 0.0 for chunk_id in pool}

    for method, ids in lists.items():
        for position, chunk_id in enumerate(ids, 1):
            if chunk_id in scores:
                scores[chunk_id] += weights[method] / (60 + position)

    ranked = sorted(
        pool,
        key=lambda chunk_id: scores[chunk_id],
        reverse=True
    )[:N_TOTAL]

    documents = dict(zip(index["ids"], index["docs"]))
    metadata = dict(zip(index["ids"], index["metas"]))

    return (
        [documents[chunk_id] for chunk_id in ranked],
        [metadata[chunk_id] for chunk_id in ranked]
    )


def retrieve(question):
    question_embedding = model.encode(question).tolist()
    mentioned_companies = find_mentioned_companies(question, company_aliases)

    chunks = []
    pages = []

    if mentioned_companies:
        for company in mentioned_companies:
            company_chunks, company_metas = retrieve_one(
                keyword_indexes[company], company, question, question_embedding
            )
            chunks.extend(company_chunks)
            pages.extend(company_metas)
    else:
        chunks, pages = retrieve_one(keyword_indexes["__all__"], None, question, question_embedding)

    return chunks, pages


def asks_only_fy2026(question):
    years = re.findall(r"\bFY\s*(20\d{2})(?!\s*[-–/])\b", question, re.IGNORECASE)
    ranges = re.findall(r"\b(?:FY\s*)?(20\d{2})\s*[-–/]\s*(\d{2}|20\d{2})\b", question, re.IGNORECASE)
    return bool(years or ranges) and all(year == "2026" for year in years) and all(
        (start, end) in {("2025", "26"), ("2025", "2026")}
        for start, end in ranges
    )


def get_answer(question, include_sources=False):
    mentioned_companies = find_mentioned_companies(question, company_aliases)

    if len(mentioned_companies) >= 2 and "revenue" in question.lower() and not CALCULATOR_ENABLED:
        message = (
            "A reliable cross-company revenue comparison is not available yet. "
            "The fiscal year, reporting basis, metric definition, and units "
            "must be verified against the source annual reports."
        )
        if include_sources:
            return {"answer": message, "retrieved_sources": []}
        return message

    calculator_result = None

    if CALCULATOR_ENABLED and len(mentioned_companies) >= 2 and "revenue" in question.lower() and asks_only_fy2026(question):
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

        if len(company_numbers) == len(mentioned_companies):
            calculator_result = compare_revenues(company_numbers)
        else:
            print("Companies with numbers found:", list(company_numbers.keys()))

    chunks, pages = retrieve(question)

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

    answer = response.choices[0].message.content

    if not include_sources:
        return answer

    sources = []
    seen = set()

    for meta in pages:
        company = meta.get("company")
        page = meta.get("page")
        key = (company, page)

        if page is not None and key not in seen:
            seen.add(key)
            sources.append({"company": company, "page": page})

    return {"answer": answer, "retrieved_sources": sources}