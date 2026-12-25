from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .config import CORS_ORIGIN_REGEX
from .schemas import OptimizeRequest, OptimizeResponse
from .services.knowledge_base import KnowledgeBaseService
from .services.optimization_service import optimize_with_retriever
from .services.retrieval_v4 import ProductRetrieverV4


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
# The API serves v4; evaluators keep using the frozen v3 retriever.
product_retriever = ProductRetrieverV4(knowledge_base)


@app.get("/health")
def health() -> dict:
    return {
        "status": "ok",
        "model_loaded": False,
    }


# Fields returned only when the client opts in with include_retrieval=true,
# so existing clients keep receiving exactly the original response shape.
OPT_IN_RESPONSE_FIELDS = {"equivalent_terms", "retrieval"}


@app.post("/api/v1/optimize", response_model=OptimizeResponse)
def optimize(request: OptimizeRequest) -> JSONResponse:
    response = optimize_with_retriever(
        request.product_name,
        request.language,
        product_retriever,
    )
    excluded = None if request.include_retrieval else OPT_IN_RESPONSE_FIELDS
    return JSONResponse(response.model_dump(mode="json", exclude=excluded))

