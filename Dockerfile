# API (FastAPI + EstNLTK). Railway: teenuse Root Directory = / (repo juur).
FROM python:3.11-slim
WORKDIR /app
ENV PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 PYTHONPATH=/app

# Paigalda ainult sõltuvused (pyproject.toml-ist); projekti ennast ei paigaldata, see töötab /app alt,
# sest db.py loeb skeemi failist /app/sql/.
COPY pyproject.toml ./
RUN python -c "import tomllib; print('\n'.join(tomllib.load(open('pyproject.toml','rb'))['project']['dependencies']))" > requirements.txt \
 && pip install -r requirements.txt \
 && python -c "import nltk; nltk.download('punkt_tab')"

COPY lawdb ./lawdb
COPY sql ./sql
# Soojenda lemmatiseerija ehitamisel, et vead ilmneksid siin, mitte käivitamisel
RUN python -c "from lawdb.lemmas import Lemmatizer; print(Lemmatizer().lemmatize('lepingu tühistamine'))"

CMD ["sh", "-c", "uvicorn lawdb.api:app --host 0.0.0.0 --port ${PORT:-8000}"]
