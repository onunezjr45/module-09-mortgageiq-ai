FROM python:3.11-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY requirements.txt .
RUN python -m pip install --no-cache-dir -r requirements.txt
RUN useradd --create-home --uid 10001 appuser
COPY app.py api_client.py ./
COPY .streamlit/ .streamlit/
USER appuser
EXPOSE 8501
CMD ["streamlit","run","app.py","--server.address","0.0.0.0","--server.port","8501"]
