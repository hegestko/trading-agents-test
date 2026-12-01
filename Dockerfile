FROM python:3.12-slim
# git wird nur für das optionale TradingAgents-Extra gebraucht (Installation von GitHub)
RUN apt-get update && apt-get install -y --no-install-recommends git && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY pyproject.toml ./
COPY agentdesk ./agentdesk
# Standard: Claude-Agent und Alpaca-Papierkonto. Mit TradingAgents:
#   docker compose build --build-arg EXTRAS=claude,alpaca,tradingagents
ARG EXTRAS=claude,alpaca,ui
RUN pip install --no-cache-dir ".[${EXTRAS}]"
ENV DATA_DIR=/app/data
CMD ["agentdesk", "run"]
