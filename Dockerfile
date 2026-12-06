FROM python:3.11.9-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /opt/harness

COPY requirements.txt ./
RUN python -m pip install --upgrade pip \
    && python -m pip install -r requirements.txt

COPY evaluator ./evaluator
COPY tasks ./tasks
COPY scripts ./scripts

RUN useradd --create-home --uid 10001 evaluator \
    && chown -R evaluator:evaluator /opt/harness

USER evaluator

ENTRYPOINT ["python", "-m", "evaluator"]
CMD ["list"]
