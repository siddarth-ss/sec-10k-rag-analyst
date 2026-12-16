"""
FastAPI wrapper around the SEC 10-K RAG pipeline.

Run:   uvicorn api:app --reload
Docs:  http://127.0.0.1:8000/docs
"""
from contextlib import asynccontextmanager

import anthropic
from dotenv import load_dotenv
from fastapi import FastAPI
from pydantic import BaseModel, Field

from answer import MODEL, answer
from search import Searcher

load_dotenv()
state = {}


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Load the heavy objects once at startup, not on every request
    state["searcher"] = Searcher()
    state["client"] = anthropic.Anthropic()
    yield
    state.clear()


app = FastAPI(title="SEC 10-K RAG Analyst", lifespan=lifespan)


class AskRequest(BaseModel):
    question: str = Field(min_length=3, max_length=500)


class Source(BaseModel):
    n: int
    chunk_id: str
    ticker: str
    score: float
    preview: str


class AskResponse(BaseModel):
    answer: str
    sources: list[Source]
    tickers: list[str]
    search_query: str
    model: str
    retrieval_s: float
    generation_s: float
    input_tokens: int
    output_tokens: int


@app.get("/health")
def health():
    return {"status": "ok", "model": MODEL}


@app.post("/ask", response_model=AskResponse)
def ask(req: AskRequest):
    # Plain `def` (not async): answer() is blocking, so FastAPI runs it in a worker thread
    text, results, log = answer(req.question, state["searcher"], state["client"])
    sources = [
        Source(
            n=i,
            chunk_id=chunk["chunk_id"],
            ticker=chunk["ticker"],
            score=round(float(score), 4),
            preview=chunk["text"][:200],
        )
        for i, (chunk, score) in enumerate(results, start=1)
    ]
    return AskResponse(
        answer=text,
        sources=sources,
        tickers=log["tickers"],
        search_query=log["search_query"],
        model=log["model"],
        retrieval_s=log["retrieval_s"],
        generation_s=log["generation_s"],
        input_tokens=log["input_tokens"],
        output_tokens=log["output_tokens"],
    )