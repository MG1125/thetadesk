#!/bin/bash
# Start FastAPI privately, then Next.js on the public port. If either exits, the container exits.
set -e
cd /app/backend
uvicorn app.main:app --host 127.0.0.1 --port 8000 &
cd /app/frontend
HOSTNAME=0.0.0.0 node server.js &
wait -n
exit 1
