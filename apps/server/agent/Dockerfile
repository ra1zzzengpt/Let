FROM python:3.12-alpine

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    AGENT_PORT=8787 \
    AGENT_INTERVAL=3

WORKDIR /app
COPY agent.py /app/agent.py

# Fail the build immediately if the application has a syntax error.
RUN python -m py_compile /app/agent.py

EXPOSE 8787
HEALTHCHECK --interval=30s --timeout=3s --start-period=5s --retries=3 \
    CMD wget -qO- "http://127.0.0.1:${AGENT_PORT}/healthz" >/dev/null || exit 1

ENTRYPOINT ["python", "-u", "/app/agent.py"]
