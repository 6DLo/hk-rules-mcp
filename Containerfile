FROM python:3.12-slim
WORKDIR /app
COPY pyproject.toml README.md LICENSE ./
COPY server ./server
COPY facts ./facts
COPY vectors ./vectors
RUN pip install --no-cache-dir .
EXPOSE 8080
CMD ["python3", "-m", "server.mcp_server", "--host", "0.0.0.0", "--port", "8080"]
