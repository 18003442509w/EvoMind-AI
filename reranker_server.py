import os
from fastapi import FastAPI
from pydantic import BaseModel
from sentence_transformers import CrossEncoder

MODEL_NAME = os.getenv("MODEL_NAME", "BAAI/bge-reranker-v2-m3")
model = CrossEncoder(MODEL_NAME)
app = FastAPI()


class RerankRequest(BaseModel):
    query: str
    documents: list[str]
    top_k: int = 10


class RerankResponse(BaseModel):
    indices: list[int]
    scores: list[float]


@app.post("/rerank", response_model=RerankResponse)
def rerank(req: RerankRequest):
    pairs = [(req.query, doc) for doc in req.documents]
    scores = model.predict(pairs).tolist()
    scored = sorted(enumerate(scores), key=lambda x: x[1], reverse=True)
    indices = [i for i, _ in scored[: req.top_k]]
    top_scores = [s for _, s in scored[: req.top_k]]
    return RerankResponse(indices=indices, scores=top_scores)


@app.get("/health")
def health():
    return {"status": "ok", "model": MODEL_NAME}


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=9000)
