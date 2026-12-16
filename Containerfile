FROM python:3.12-slim@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016
ENV PYTHONUNBUFFERED=1 PYTHONPATH=/app
WORKDIR /app
COPY requirements.lock pyproject.toml README.md LICENSE server.json roadmap.json ./
COPY server ./server
COPY facts ./facts
RUN pip install --no-cache-dir --require-hashes --no-deps -r requirements.lock && useradd -r -u 10001 appuser
USER 10001
EXPOSE 8080
CMD ["python3", "-m", "server.mcp_server", "--host", "0.0.0.0"]
