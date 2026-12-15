import os
from pathlib import Path
from dotenv import load_dotenv

# Resolve .env from project root regardless of CWD
_env_path = Path(__file__).resolve().parent.parent.parent / ".env"
load_dotenv(_env_path)

# Polygon.io rebranded to Massive in 2025. Either variable name works, and
# api.polygon.io still serves requests; set POLYGON_BASE_URL to
# https://api.massive.com to use the new host.
POLYGON_API_KEY: str = (os.getenv("POLYGON_API_KEY") or os.getenv("MASSIVE_API_KEY") or "").strip()
POLYGON_BASE_URL: str = os.getenv("POLYGON_BASE_URL", "https://api.polygon.io").rstrip("/")
ANTHROPIC_API_KEY: str = os.getenv("ANTHROPIC_API_KEY", "")
