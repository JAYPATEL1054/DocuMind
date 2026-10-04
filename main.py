from fastapi import FastAPI
from pydantic import BaseModel
from rag_engine import get_answer

app = FastAPI()


class QuestionRequest(BaseModel):
    question: str


@app.post("/ask")
def ask_question(request: QuestionRequest):
    answer = get_answer(request.question)
    return {"answer": answer}