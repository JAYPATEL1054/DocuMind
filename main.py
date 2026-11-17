from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from rag_engine import get_answer

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5180", "http://localhost:5180"],
    allow_methods=["*"],
    allow_headers=["*"],
)


class QuestionRequest(BaseModel):
    question: str = Field(min_length=3, max_length=1000)


@app.post("/ask")
def ask_question(request: QuestionRequest):
    question = request.question.strip()

    if len(question) < 3:
        raise HTTPException(
            status_code=422,
            detail="Question must contain at least 3 characters."
        )

    try:
        result = get_answer(question, include_sources=True)
    except Exception:
        raise HTTPException(
            status_code=503,
            detail="The AI service is temporarily unavailable."
        ) from None

    return result


@app.get("/health")
def health():
    return {"status": "ok"}
