import os
from pathlib import Path
from dotenv import load_dotenv

# Resolve .env from project root regardless of CWD
_env_path = Path(__file__).resolve().parent.parent.parent / ".env"
load_dotenv(_env_path)

POLYGON_API_KEY: str = os.getenv("POLYGON_API_KEY", "")
ANTHROPIC_API_KEY: str = os.getenv("ANTHROPIC_API_KEY", "")
