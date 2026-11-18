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
    "TCS": ["tcs", "tata consultancy services"],
    "Infosys": ["infosys", "infy"],
    "Reliance Industries": ["reliance", "ril"],
    "HDFC Bank": ["hdfc"],
    "Maruti Suzuki": ["maruti", "msil"],
}


def find_mentioned_companies(question, company_aliases):
    mentioned = []

    for company, aliases in company_aliases.items():
        candidates = [company, *aliases]

        for alias in candidates:
            pattern = (
                r"(?<![\w-])"
                + re.escape(alias)
                + r"(?![\w-])"
            )

            if re.search(pattern, question, re.IGNORECASE):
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

    baseline = list(dict.fromkeys(primary + vector_ids))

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

    all_scope_pattern = (
        r"\b(?:(?:all|each|every|any)(?:\s+of)?\s+"
        r"(?:(?:the|these|our)\s+)?(?:(?:five|5)\s+)?"
        r"|(?:(?:the|these|our)\s+)?(?:five|5)\s+)"
        r"(?:compan(?:y|ies)|firms?|business(?:es)?|(?:annual\s+)?reports?)\b"
    )
    all_companies_requested = bool(
        re.search(all_scope_pattern, question, re.IGNORECASE)
    )

    implicit_ranking_requested = (
        not mentioned_companies
        and bool(re.search(
            r"\b(?:company|companies|firm|firms|business|businesses)\b",
            question,
            re.IGNORECASE,
        ))
        and bool(re.search(
            r"\b(?:highest|lowest|largest|smallest|biggest|most|least|best|top|rank|ranking)\b",
            question,
            re.IGNORECASE,
        ))
    )

    all_companies_requested = (
        all_companies_requested or implicit_ranking_requested
    )

    if all_companies_requested:
        mentioned_companies = list(company_aliases.keys())

    chunks = []
    pages = []

    if mentioned_companies:
        broad_comparison = (
            len(mentioned_companies) >= 2
            and re.search(r"\b(?:compare|comparison|versus|vs)\b", question, re.IGNORECASE)
            and not re.search(
                r"\b(?:revenue|profit|income|margin|ebitda|net worth|assets|csr|employees|headcount)\b",
                question,
                re.IGNORECASE,
            )
        )
        for company in mentioned_companies:
            search_question = (
                f"{company} business overview main services products operations industry"
                if broad_comparison else question
            )
            search_embedding = (
                model.encode(search_question).tolist()
                if broad_comparison else question_embedding
            )
            if all_companies_requested:
                topic_question = re.sub(
                    all_scope_pattern, " ", question, flags=re.IGNORECASE
                ).strip()
                search_question = f"{company} {topic_question}".strip()
                search_embedding = model.encode(search_question).tolist()

            company_chunks, company_metas = retrieve_one(
                keyword_indexes[company], company, search_question, search_embedding
            )

            if all_companies_requested:
                company_chunks = company_chunks[:4]
                company_metas = company_metas[:4]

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



def needs_verified_numeric_comparison(question, companies):
    metric = re.search(
        r"\b(?:revenue|turnover|sales|profits?|income|margins?|"
        r"ebitda|net\s+worth|assets?|deposits?|advances?|"
        r"earnings|eps|employees?|headcount|workforce|"
        r"debt|cash\s+flow)\b",
        question, re.IGNORECASE
    )

    if not metric:
        return False

    multiple_companies = len(companies) >= 2

    all_companies = bool(re.search(
        r"\b(?:all|each|every)\b.{0,45}"
        r"\b(?:company|companies|firms|businesses|reports)\b",
        question, re.IGNORECASE
    ))

    implicit_ranking = (
        not companies
        and bool(re.search(
            r"\b(?:highest|lowest|largest|smallest|biggest|"
            r"most|least|top|rank|ranking)\b",
            question, re.IGNORECASE
        ))
    )

    return multiple_companies or all_companies or implicit_ranking



def try_verified_yoy_answer(question, companies):
    """Calculate grounded YoY revenue growth from retrieved PDF pages."""

    if not re.search(
        r"\b(?:yoy|year[\s-]*over[\s-]*year|percentage growth)\b",
        question, re.IGNORECASE
    ):
        return None

    supported_metrics = (
        "revenue from operations",
        "total income",
    )

    matched_metrics = [
        metric for metric in supported_metrics
        if re.search(
            r"\b" + r"\s+".join(
                re.escape(word) for word in metric.split()
            ) + r"\b",
            question,
            re.IGNORECASE,
        )
    ]

    if not matched_metrics:
        return None

    if len(matched_metrics) != 1:
        return {
            "answer": "Please specify exactly one financial metric.",
            "retrieved_sources": [],
        }

    metric = matched_metrics[0]

    def unavailable(reason):
        return {"answer": reason, "retrieved_sources": []}

    if len(companies) != 1:
        return unavailable("Please specify exactly one company.")

    company = companies[0]

    year_matches = re.findall(
        r"\bFY\s*(20\d{2})\b", question, re.IGNORECASE
    )

    if not year_matches:
        return unavailable(
            "Please specify the target financial year, such as FY2026."
        )

    target_year = max(int(year) for year in year_matches)

    if any(
        abs(target_year - int(year)) > 1
        for year in year_matches
    ):
        return unavailable("The requested financial years are ambiguous.")

    bases = [
        basis for basis in ("standalone", "consolidated")
        if re.search(r"\b" + basis + r"\b", question, re.IGNORECASE)
    ]

    if len(bases) != 1:
        return unavailable(
            "Please specify standalone or consolidated reporting basis."
        )

    basis = bases[0]
    current_year = f"FY{target_year}"
    previous_year = f"FY{target_year - 1}"

    import pymupdf
    from pathlib import Path
    from ingest import DOCUMENTS
    from financial_pipeline import collect_financial_candidates
    from financial_math import calculate_year_over_year

    pdf_path = DOCUMENTS.get(company)

    if not pdf_path:
        return unavailable("Company annual report not configured.")

    pdf_path = Path(__file__).resolve().parent / pdf_path

    if not pdf_path.is_file():
        return unavailable("The company annual report is unavailable.")

    chunks, sources = retrieve(question)

    retrieved_pages = set()

    for source in sources:
        if source.get("company") != company:
            continue

        try:
            retrieved_pages.add(int(source["page"]))
        except (ValueError, TypeError, KeyError):
            continue

    candidates = []

    with pymupdf.open(pdf_path) as document:
        for page_number in sorted(retrieved_pages):

            if not 1 <= page_number <= len(document):
                continue

            page = document[page_number - 1]

            records = collect_financial_candidates(
                page, metric, company
            )

            approved = [
                record for record in records
                if record.get("calculation_ready") is True
                and record.get("reporting_basis") == basis
            ]

            current = [
                record for record in approved
                if record.get("financial_year") == current_year
            ]

            previous = [
                record for record in approved
                if record.get("financial_year") == previous_year
            ]

            if len(current) != 1 or len(previous) != 1:
                continue

            try:
                calculation = calculate_year_over_year(
                    current[0], previous[0]
                )
            except ValueError:
                continue

            candidates.append(calculation)

    if not candidates:
        return unavailable(
            "I could not verify both years of financial evidence "
            "from the retrieved annual-report pages."
        )

    amount_pairs = {
        (
            item["current_amount_crore"],
            item["previous_amount_crore"]
        )
        for item in candidates
    }

    if len(amount_pairs) != 1:
        return unavailable(
            "Conflicting financial figures were found. "
            "The calculation was not performed."
        )

    result = candidates[0]

    pages = sorted(set(result["source_pages"]))
    citations = " ".join(
        f"[{company} | Page {page}]" for page in pages
    )

    answer = (
        f"{company}'s {basis} {metric} changed "
        f"from ₹{result['previous_amount_crore']} crore "
        f"in {previous_year} to "
        f"₹{result['current_amount_crore']} crore "
        f"in {current_year}. "
        f"The year-over-year change was "
        f"₹{result['change_crore']} crore "
        f"({result['growth_percent']}%). "
        f"{citations}"
    )

    return {
        "answer": answer,
        "retrieved_sources": [
            {"company": company, "page": page}
            for page in pages
        ],
    }



def try_verified_financial_comparison_answer(question, companies):
    """Compare compatible, source-approved financial records."""
    import re
    from pathlib import Path
    import pymupdf
    from decimal import Decimal
    from ingest import DOCUMENTS
    from financial_pipeline import collect_financial_candidates
    from financial_math import compare_financial_records, TO_CRORE

    is_comparison = bool(re.search(
        r"\b(?:compare|rank|ranking|highest|lowest|largest|smallest|biggest)\b",
        question, re.I
    ))

    is_single_company_metric = (
        len(companies) == 1
        and bool(re.search(
            r"\b(?:revenue|turnover|sales|total\s+income)\b",
            question, re.I
        ))
    )

    if not (is_comparison or is_single_company_metric):
        return None

    metrics = []
    if re.search(
        r"\b(?:revenue(?:\s+from\s+operations)?|turnover|sales)\b",
        question, re.I
    ):
        metrics.append("revenue from operations")

    if re.search(r"\btotal\s+income\b", question, re.I):
        metrics.append("total income")

    if not metrics or not companies:
        return None

    def unavailable(message):
        return {"answer": message, "retrieved_sources": []}

    if len(metrics) != 1:
        return unavailable("Please specify exactly one financial metric.")

    if re.search(
        r"\b(?:growth|yoy|year[\s-]*over[\s-]*year|percentage change)\b",
        question, re.I
    ):
        return unavailable(
            "Growth-rate comparisons require separate verified calculations."
        )

    year_range = re.search(
        r"\bFY\s*20\d{2}\s*[-–/]\s*(?:20)?(\d{2})\b",
        question, re.I
    )
    years = (
        {"20" + year_range.group(1)}
        if year_range
        else set(re.findall(r"\bFY\s*(20\d{2})\b", question, re.I))
    )
    bases = [
        b for b in ("standalone", "consolidated")
        if re.search(r"\b" + b + r"\b", question, re.I)
    ]

    if len(years) > 1 or len(bases) > 1:
        return unavailable(
            "Specify exactly one financial year and reporting basis."
        )

    metric = metrics[0]
    financial_year = "FY" + (next(iter(years)) if years else "2026")
    basis = bases[0] if bases else "consolidated"
    selected = []

    for company in companies:
        relative_path = DOCUMENTS.get(company)

        if not relative_path:
            return unavailable(f"Annual report not configured for {company}.")

        pdf_path = Path(__file__).resolve().parent / relative_path

        if not pdf_path.is_file():
            return unavailable(f"Annual report unavailable for {company}.")

        search_query = (
            f"{company} {basis} {metric} {financial_year} "
            "financial statement profit and loss"
        )

        _, sources = retrieve(search_query)
        page_numbers = set()

        for source in sources:
            if source.get("company") == company:
                try:
                    page_numbers.add(int(source["page"]))
                except (TypeError, ValueError, KeyError):
                    pass

        approved = []

        with pymupdf.open(pdf_path) as doc:
            for number in sorted(page_numbers):
                if not 1 <= number <= len(doc):
                    continue

                page = doc[number - 1]

                headers = {
                    " ".join(line.split()).casefold()
                    for line in page.get_text(
                        "text", sort=True
                    ).splitlines()[:15]
                }

                primary_statement = (
                    f"{basis} financial statements" in headers
                    and (
                        f"{basis} statement of profit and loss" in headers
                        or f"{basis} profit and loss account" in headers
                    )
                )

                for record in collect_financial_candidates(
                    page, metric, company
                ):
                    if (
                        record.get("calculation_ready") is True
                        and record.get("financial_year") == financial_year
                        and record.get("reporting_basis") == basis
                    ):
                        approved.append({
                            **record,
                            "_primary_statement": primary_statement,
                        })

        if not approved:
            return unavailable(
                f"Could not verify {company}'s {basis} {metric} "
                f"for {financial_year} from retrieved report pages."
            )

        amounts = {
            Decimal(str(r["amount"])) * TO_CRORE[r["unit"]]
            for r in approved
        }

        if len(amounts) != 1:
            primary_records = [
                r for r in approved
                if r["_primary_statement"]
            ]

            primary_amounts = {
                Decimal(str(r["amount"])) * TO_CRORE[r["unit"]]
                for r in primary_records
            }

            if len(primary_amounts) != 1:
                return unavailable(
                    f"Conflicting approved financial figures for {company}."
                )

            approved = primary_records

        selected.append(
            min(approved, key=lambda r: r["source_page"])
        )

    if len(selected) == 1:
        item = selected[0]
        amount_crore = (
            Decimal(str(item["amount"])) * TO_CRORE[item["unit"]]
        )
        company = companies[0]
        page = item["source_page"]

        return {
            "answer": (
                f"{company} {financial_year} {basis} {metric}: "
                f"₹{amount_crore} crore "
                f"[{company} | Page {page}]"
            ),
            "retrieved_sources": [
                {"company": company, "page": page}
            ],
        }

    try:
        result = compare_financial_records(selected)
    except ValueError as error:
        return unavailable(
            "Financial comparison rejected: " + str(error)
        )

    lines = [
        f"{result['financial_year']} {basis} {metric} ranking "
        "(INR crore):"
    ]

    sources = []

    for rank, item in enumerate(result["ranking"], 1):
        company = item["company"]
        page = item["source_page"]

        lines.append(
            f"{rank}. {company}: ₹{item['amount_crore']} crore "
            f"[{company} | Page {page}]"
        )

        sources.append({"company": company, "page": page})

    return {
        "answer": "\n".join(lines),
        "retrieved_sources": sources,
    }


def get_answer(question, include_sources=False):
    mentioned_companies = find_mentioned_companies(question, company_aliases)

    verified_yoy = try_verified_yoy_answer(
        question, mentioned_companies
    )

    if verified_yoy is not None:
        return verified_yoy if include_sources else verified_yoy["answer"]

    verified_comparison = try_verified_financial_comparison_answer(
        question, mentioned_companies
    )

    if verified_comparison is not None:
        return (
            verified_comparison if include_sources
            else verified_comparison["answer"]
        )

    if needs_verified_numeric_comparison(question, mentioned_companies):
        message = (
            "A reliable cross-company numerical comparison is not available yet. "
            "The financial year, metric definition, reporting basis, units, "
            "and source evidence must be verified before calculating."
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

    labeled_chunks = [f"[{page.get('company', 'Unknown')} | Page {page['page']}] {clean_currency(text)}" for text, page in zip(chunks, pages)]
    # Limit generic RAG context to avoid oversized LLM requests.
    unique_companies = len({
        meta.get("company") for meta in pages
    })

    max_per_company = 3 if unique_companies > 1 else 6
    counts = {}
    selected_chunks = []
    selected_pages = []

    for labeled, meta in zip(labeled_chunks, pages):
        company = meta.get("company", "Unknown")

        if counts.get(company, 0) >= max_per_company:
            continue

        selected_chunks.append(labeled[:750])
        selected_pages.append(meta)
        counts[company] = counts.get(company, 0) + 1

    pages = selected_pages
    context = "\n\n".join(selected_chunks)

    if calculator_result:
        prompt = f"""Use the following verified calculation and context to answer the question. The calculation below has already been computed correctly — repeat it exactly, do not recalculate or second-guess it.

Verified calculation: {calculator_result}

Context:
{context}

Question: {question}"""
    else:
        prompt = f"""Use the following context to answer the question. Each excerpt starts with a company and PDF page label, like [TCS | Page 54].
Use only evidence from the supplied context.
Cite company-specific facts using the exact company and page pairs provided.
Never invent page citations or attribute one company's evidence to another.
If supporting evidence is missing, acknowledge the limitation.
For broad comparisons, use a concise table with 4 to 6 relevant aspects.
Do not claim a company's operations are limited to one country unless the context explicitly establishes that.
If the question is ambiguous or lacks a comparison criterion,
ask one concise clarifying question instead of guessing.
For broad company overview questions, prioritize the company's
business, operations, strategy, and relevant report highlights.
Avoid unrelated financial figures or executive remuneration.
For comparisons, provide a clear and concise structure.
Only compare financial metrics when their definitions, reporting
basis, financial years, and units are compatible and supported
by the provided context.
Never invent financial figures, rankings, or unsupported facts.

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

    answer = response.choices[0].message.content or ""
    answer = answer.replace("【", "[").replace("】", "]")

    broad_company_comparison = (
        len(mentioned_companies) >= 2
        and re.search(r"\b(?:compare|comparison|versus|vs)\b", question, re.IGNORECASE)
        and not re.search(
            r"\b(?:revenue|profit|income|margin|ebitda|net worth|assets|csr|employees|headcount)\b",
            question,
            re.IGNORECASE,
        )
    )

    if broad_company_comparison:
        def normalize_company(name):
            return re.sub(r"\s+", " ", str(name)).strip().casefold()

        allowed = {
            (normalize_company(meta["company"]), str(meta["page"]))
            for meta in pages
            if meta.get("company") and meta.get("page") is not None
        }
        required = {normalize_company(name) for name in mentioned_companies}

        def citations_valid(text):
            matches = re.findall(
                r"\[\s*\*{0,2}\s*([^|\]\n]+?)\s*\|\s*Page\s*(\d+)\s*\*{0,2}\s*\]",
                text,
                flags=re.IGNORECASE,
            )
            cited = {(normalize_company(name), page) for name, page in matches}
            bare_pages = re.search(
                r"\[\s*\*{0,2}\s*Page\s*\d+",
                text,
                flags=re.IGNORECASE,
            )
            return (
                bool(cited)
                and not bare_pages
                and cited.issubset(allowed)
                and required.issubset({company for company, _ in cited})
            )

        if not citations_valid(answer):
            allowed_list = ", ".join(
                f"{company} | Page {page}"
                for company, page in sorted(allowed)
            )
            repair_instruction = (
                "Rewrite the comparison concisely. Use only these exact "
                "company-page citations: " + allowed_list + ". "
                "Cite at least one supported source for EACH requested company: "
                + ", ".join(mentioned_companies)
                + ". Remove unsupported facts, "
                "unverified geographic restrictions, and references to "
                "unrelated companies. Do not invent citations."
            )
            repaired = groq_client.chat.completions.create(
                model="openai/gpt-oss-20b",
                messages=[
                    {"role": "user", "content": prompt},
                    {"role": "assistant", "content": answer},
                    {"role": "user", "content": repair_instruction},
                ],
            )
            candidate = repaired.choices[0].message.content or ""
            candidate = candidate.replace("【", "[").replace("】", "]")
            answer = (
                candidate
                if citations_valid(candidate)
                else "I could not produce a comparison with verified source references."
            )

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