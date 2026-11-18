FROM python:3.13-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir --retries 5 --timeout 120 torch --index-url https://download.pytorch.org/whl/cpu
RUN pip install --no-cache-dir --retries 5 --timeout 120 -r requirements.txt

COPY main.py rag_engine.py table_utils.py ingest.py financial_evidence.py financial_validation.py financial_pipeline.py financial_math.py ./

EXPOSE 8000

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]