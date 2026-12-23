FROM python:3.12-slim@sha256:d348349087e79cfc52b4a3eda389c62ff9cee8f71f01cafb9e0f4e3e7eb70c14
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=/app
WORKDIR /app
COPY requirements.lock pyproject.toml README.md LICENSE NOTICE server.json roadmap.json ./
COPY hk_rules_mcp ./hk_rules_mcp
COPY facts ./facts
RUN pip install --no-cache-dir --require-hashes --no-deps -r requirements.lock && useradd -r -M -u 10001 -s /usr/sbin/nologin appuser
USER 10001
EXPOSE 8080
CMD ["python3", "-m", "hk_rules_mcp.mcp_server", "--host", "0.0.0.0"]
