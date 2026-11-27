FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /service

COPY requirements.txt .
RUN python -m pip install --no-cache-dir pip==26.3 setuptools==84.2.1 \
    && python -m pip install --no-cache-dir -r requirements.txt \
    && useradd --create-home claimmesh \
    && install -d -o claimmesh -g claimmesh /service/.chroma
COPY app ./app

USER claimmesh
ENV PORT=8000
EXPOSE 8000
CMD ["sh", "-c", "exec python -m uvicorn app.main:app --host 0.0.0.0 --port \"${PORT}\""]
