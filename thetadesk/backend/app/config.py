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
# Tradier: options chains + VIX. A brokerage-account token gets real-time
# data with Greeks/IV; TRADIER_ENV=sandbox for a 15-min delayed sandbox token.
TRADIER_API_TOKEN: str = (os.getenv("TRADIER_API_TOKEN") or "").strip()
TRADIER_BASE_URL: str = (
    "https://sandbox.tradier.com/v1"
    if os.getenv("TRADIER_ENV", "production").strip().lower() == "sandbox"
    else "https://api.tradier.com/v1"
)
ANTHROPIC_API_KEY: str = os.getenv("ANTHROPIC_API_KEY", "")
