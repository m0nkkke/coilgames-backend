FROM python:3.11-slim

WORKDIR /app

RUN pip install --no-cache-dir \
    fastapi \
    uvicorn \
    sqlalchemy \
    asyncpg \
    python-dotenv \
    httpx

COPY main.py .
COPY editor.html .

CMD ["python", "main.py"]