# DocuMind - Financial Annual Report RAG Assistant

DocuMind is a full-stack, evidence-grounded Retrieval-Augmented Generation (RAG) application for querying and comparing corporate annual reports.

It combines hybrid search, LLM-based question answering, PDF citations, and independently validated financial calculations.

## Supported Annual Reports

FY2025-26 annual reports for:

- Tata Consultancy Services (TCS)
- Infosys
- Reliance Industries
- HDFC Bank
- Maruti Suzuki India

## Technology Stack

| Layer | Technology |
|---|---|
| Language | Python |
| API | FastAPI |
| Frontend | React, Vite |
| Embeddings | BGE via Sentence Transformers |
| Keyword retrieval | BM25 |
| Vector database | ChromaDB |
| LLM | Groq API (GPT-OSS) |
| PDF processing | PyMuPDF, pypdf |
| Deployment | Docker |
| Evaluation | Custom retrieval benchmarks |

## Architecture

1. Load annual-report PDFs.
2. Extract text and prepare indexed document chunks.
3. Generate dense embeddings and store vectors in ChromaDB.
4. Build BM25 indexes for keyword retrieval.
5. Detect company scope and retrieve relevant evidence.
6. Use verified financial evidence for supported numerical questions.
7. Otherwise generate context-grounded answers with Groq.
8. Validate source references and return the answer through FastAPI.
9. Display answers and report pages in the React frontend.

The application does not rely on hardcoded financial answers or fixed PDF citations.

## Key Features

- Natural-language annual-report question answering
- Hybrid keyword and semantic retrieval
- Single-company and multi-company queries
- Consolidated and standalone financial analysis
- Verified year-over-year calculations
- Compatible financial-metric comparisons
- Company-specific PDF page citations
- Multi-company qualitative analysis
- React interface with structured source display
- Containerized FastAPI backend

## Project Structure

```text
DocuMind/
  main.py
  rag_engine.py
  ingest.py
  table_utils.py
  financial_evidence.py
  financial_validation.py
  financial_pipeline.py
  financial_math.py
  evaluate.py
  requirements.txt
  Dockerfile
  frontend/
  eval/
  data/          # Local PDFs, not committed
  chroma_db/     # Local vector index, not committed
```

## Environment Setup

Use Python 3.13 with a virtual environment.

### Windows PowerShell

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install torch --index-url https://download.pytorch.org/whl/cpu
pip install -r requirements.txt
Copy-Item .env.example .env
```

Set your Groq API key in `.env`.

The required PDF filenames and paths are configured in `ingest.py`.

Place the annual reports in `data/` and build the ChromaDB index using the ingestion pipeline before starting the application.

PDF reports, credentials, and generated vector indexes are not committed to GitHub.

### Local Backend

```powershell
uvicorn main:app --host 127.0.0.1 --port 8000
```

API documentation: http://localhost:8000/docs

### React Frontend

Open another PowerShell terminal:

```powershell
cd frontend
npm install
.\node_modules\.bin\vite.cmd --host localhost --port 5173 --strictPort
```

Frontend: http://localhost:5173

The frontend supports the `VITE_API_URL` environment variable. Its default backend address is `http://127.0.0.1:8000`.

## Docker Backend

Build the image from the project root:

```powershell
docker build -t documind-backend .
```

Run the container with your local PDF and ChromaDB folders mounted:

```powershell
docker run --rm -d --name documind-api -p 8000:8000 --env-file .env --mount "type=bind,source=$((Resolve-Path .\data).Path),target=/app/data,readonly" --mount "type=bind,source=$((Resolve-Path .\chroma_db).Path),target=/app/chroma_db" documind-backend
```

The first startup may involve loading an embedding model. Docker requires sufficient available memory.

## REST API

### GET /health

Returns backend health status.

### POST /ask

Example JSON request:

```json
{
  "question": "Compare revenue of TCS and Infosys"
}
```

Response fields:

- `answer`: Generated or financially verified answer
- `retrieved_sources`: Company and PDF page references

## Retrieval Evaluation

Three evaluation datasets are included:

- `eval/test_set.json` - 14 questions
- `eval/test_set_new.json` - 6 questions
- `eval/benchmark_50.json` - 50 questions

Recorded retrieval evaluation results:

| Metric | Result |
|---|---|
| Total evaluation questions | 70 |
| Fact/key-phrase matches | 66/70 (94.3%) |
| Expected-page matches | 55/70 (78.6%) |

These measure retrieval against the evaluation references, not overall generated-answer accuracy.

## Financial Reliability

Financial records are checked against supporting PDF evidence, including reporting year, standalone/consolidated basis, metric, and units.

Incompatible metrics must not be ranked as directly equivalent. For example, banking total income and non-financial companies' revenue from operations are different reporting metrics.

The system can decline a comparison when adequate compatible evidence is unavailable.

## Known Limitations

- Some financial rankings require additional verified evidence.
- Results depend on PDF extraction quality and report coverage.
- Language-model-generated prose may require independent factual review.
- LLM rate limits and context restrictions may affect requests.
- Initial embedding model loading can be memory intensive.
- The repository does not distribute the underlying annual-report PDFs or indexed database.

## Privacy and Reproducibility

Do not commit `.env`, API keys, annual-report datasets, virtual environments, or generated ChromaDB indexes.

To reproduce the project, prepare the configured report files and build the document indexes before running the API.

## Project Purpose

DocuMind demonstrates AI engineering skills in RAG architecture, hybrid retrieval, financial evidence validation, grounded LLM generation, evaluation, FastAPI, React, and Docker deployment.
