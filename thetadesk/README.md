# ThetaDesk

ETF options copilot for retail traders focused on defined-risk strategies.

## Stack

| Layer    | Technology                               |
|----------|------------------------------------------|
| Frontend | Next.js 14 · Tailwind CSS · TypeScript   |
| Backend  | Python FastAPI                           |
| Data     | Polygon.io options chain API             |
| AI       | Anthropic Claude API                     |

## Getting Started

### Prerequisites

- Node.js 18+
- Python 3.11+

### 1. Environment

```bash
cp .env.example .env
# fill in POLYGON_API_KEY and ANTHROPIC_API_KEY
```

### 2. Frontend

```bash
cd frontend
npm install
npm run dev
# → http://localhost:3000
```

### 3. Backend

```bash
cd backend
python -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload
# → http://localhost:8000  (docs at /docs)
```

## Project Structure

```
thetadesk/
├── frontend/
│   ├── app/              # Next.js App Router
│   ├── components/       # Header, TickerTape, ScannerPanel, DetailPanel, ...
│   └── lib/              # Types, mock data, utilities
├── backend/
│   └── app/
│       ├── api/routes/   # FastAPI route handlers
│       ├── services/     # Polygon + Claude integrations
│       └── models/       # Pydantic schemas
├── .env.example
└── README.md
```
