from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .config import CORS_ORIGIN_REGEX
from .schemas import OptimizeRequest, OptimizeResponse
from .services.knowledge_base import KnowledgeBaseService
from .services.optimization_service import optimize_with_retriever
from .services.retrieval import ProductRetriever


app = FastAPI(
    title="SupplyHunter AI Search Intelligence Engine",
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origin_regex=CORS_ORIGIN_REGEX,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)

knowledge_base = KnowledgeBaseService.from_directory()
product_retriever = ProductRetriever(knowledge_base)


@app.get("/health")
def health() -> dict:
    return {
        "status": "ok",
        "model_loaded": False,
    }


@app.post("/api/v1/optimize", response_model=OptimizeResponse)
def optimize(request: OptimizeRequest) -> OptimizeResponse:
    return optimize_with_retriever(
        request.product_name,
        request.language,
        product_retriever,
    )

