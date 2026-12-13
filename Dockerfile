FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1
WORKDIR /app
COPY pyproject.toml README.md LICENSE server.json ./
COPY server ./server
COPY facts ./facts
COPY vectors ./vectors
RUN pip install --no-cache-dir . && useradd -r -u 10001 appuser
USER 10001
EXPOSE 8080
CMD ["python3", "-m", "server.mcp_server", "--host", "0.0.0.0"]
