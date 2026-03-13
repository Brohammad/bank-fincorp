import os
from dotenv import load_dotenv
from pathlib import Path

_ENV_PATH = Path(__file__).resolve().parent.parent / ".env"
load_dotenv(dotenv_path=_ENV_PATH)


class Settings:
    """Application settings loaded from environment variables."""

    # Gemini API
    GOOGLE_API_KEY: str = os.getenv("GOOGLE_API_KEY", "")

    # Neo4j
    NEO4J_URI: str = os.getenv("NEO4J_URI", "bolt://localhost:7687")
    NEO4J_USER: str = os.getenv("NEO4J_USER", "neo4j")
    NEO4J_PASSWORD: str = os.getenv("NEO4J_PASSWORD", "fincore2024")
    NEO4J_DATABASE: str = os.getenv("NEO4J_DATABASE", "neo4j")

    # Gemini Model Assignments
    # NOTE: Updated to Gemini 3.1 model naming per request.
    MODELS = {
        "query_parser": "gemini-3.1-flash",
        "router": "gemini-3.1-flash",
        "account_agent": "gemini-3.1-flash",
        "loan_agent": "gemini-3.1-pro",
        "fraud_agent": "gemini-3.1-pro",
        "compliance_agent": "gemini-3.1-pro",
        "aggregator": "gemini-3.1-pro",
        "confidence_scorer": "gemini-3.1-flash",
        "response_formatter": "gemini-3.1-flash",
    }

    # App Settings
    APP_ENV: str = os.getenv("APP_ENV", "development")
    LOG_LEVEL: str = os.getenv("LOG_LEVEL", "DEBUG")

    # Data Paths
    BASE_DIR: Path = Path(__file__).parent.parent
    DATA_DIR: Path = BASE_DIR / "data"

    # Latency SLA
    MAX_RESPONSE_TIME_SECONDS: float = 4.0

    # MCP transport
    # Default remains in-process for stability/tests; enable HTTP to use the
    # mounted FastMCP servers under /mcp/*.
    MCP_MODE: str = os.getenv("MCP_MODE", "inprocess")  # inprocess | http
    MCP_BASE_URL: str = os.getenv("MCP_BASE_URL", "http://localhost:8000")


settings = Settings()
