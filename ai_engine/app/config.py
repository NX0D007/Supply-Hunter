import os


HOST = os.getenv("SUPPLYHUNTER_HOST", "127.0.0.1")
PORT = int(os.getenv("SUPPLYHUNTER_PORT", "8000"))
MODEL_NAME = os.getenv(
    "SUPPLYHUNTER_MODEL_NAME",
    "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2",
)
CORS_ORIGIN_REGEX = os.getenv(
    "SUPPLYHUNTER_CORS_ORIGIN_REGEX",
    r"chrome-extension://[a-p]{32}",
)

