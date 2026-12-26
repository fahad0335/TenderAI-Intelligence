FROM python:3.12-slim
COPY --from=ghcr.io/astral-sh/uv:0.14.0 /uv /usr/local/bin/uv

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 UV_PYTHON_DOWNLOADS=never \
    STREAMLIT_BROWSER_GATHER_USAGE_STATS=false TENDERAI_SHARED_SAMPLE=0 \
    TENDERAI_DB=/state/tenderai.db HF_HOME=/home/tender/.cache/huggingface

RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --create-home --uid 1000 tender && install -d -m 700 -o tender /state
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-cache
COPY modules/ modules/
COPY .streamlit/config.toml .streamlit/config.toml
COPY streamlit_app.py ./
USER tender
EXPOSE 7860
HEALTHCHECK --interval=30s --timeout=5s --start-period=45s \
    CMD ["/app/.venv/bin/python", "-c", "from urllib.request import urlopen; urlopen('http://127.0.0.1:7860/_stcore/health', timeout=3).read()"]
CMD ["/app/.venv/bin/python", "-m", "streamlit", "run", "streamlit_app.py", "--server.address=0.0.0.0", "--server.port=7860", "--server.headless=true", "--server.enableAgentApi=false"]
