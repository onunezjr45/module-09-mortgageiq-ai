FROM python:3.11-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 DATA_DIR=/app/data HF_HOME=/home/appuser/.cache/huggingface
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends build-essential libgomp1 && rm -rf /var/lib/apt/lists/*
COPY requirements*.txt ./
RUN python -m pip install --no-cache-dir --upgrade pip
RUN python -m pip install --no-cache-dir --retries 5 --timeout 90 --index-url https://download.pytorch.org/whl/cpu "torch>=2.2,<3"
RUN python -m pip install --no-cache-dir --retries 5 --timeout 90 -r requirements.txt
RUN useradd --create-home --uid 10001 appuser && mkdir -p /app/data /home/appuser/.cache/huggingface && chown -R appuser:appuser /app/data /home/appuser/.cache
COPY *.py ./
COPY docs/ docs/
COPY tests/ tests/
USER appuser
EXPOSE 8000
CMD ["uvicorn","main:app","--host","0.0.0.0","--port","8000"]
