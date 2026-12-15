# API (FastAPI + EstNLTK). Railway: teenuse juurkataloog = repo juur.
FROM python:3.11-slim
WORKDIR /app
ENV PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
COPY pyproject.toml ./
COPY lawdb ./lawdb
COPY sql ./sql
RUN pip install . && python -c "import nltk; nltk.download('punkt_tab')"
# Vabamorf/EstNLTK mudelid on wheel'is; soojenda import ehitamisel, et vigu vara märgata
RUN python -c "from lawdb.lemmas import Lemmatizer; print(Lemmatizer().lemmatize('lepingu tühistamine'))"
CMD ["sh", "-c", "uvicorn lawdb.api:app --host 0.0.0.0 --port ${PORT:-8000}"]
