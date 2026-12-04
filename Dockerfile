FROM python:3.14-slim-trixie

RUN apt-get update \
   && apt-get install -y --no-install-recommends iverilog make g++ \
    && rm -rf /var/lib/apt/lists/*

RUN pip install --no-cache-dir cocotb==2.1.0 fastapi uvicorn httpx

RUN useradd -m -u 1000 user
WORKDIR /app
COPY --chown=user:user . /app
USER user

EXPOSE 7860
CMD sh -c "exec uvicorn backend.app:app --host 0.0.0.0 --port ${PORT:-7860}"