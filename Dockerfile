FROM python:3.12-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .
# Build the vector index at image build time (also downloads the embedding model once).
RUN python -m src.retriever

EXPOSE 8000
HEALTHCHECK CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/health')"
# The API key is passed at run time:  docker run --env-file .env -p 8000:8000 merchant-support-agent
CMD ["uvicorn", "src.api:app", "--host", "0.0.0.0", "--port", "8000"]
