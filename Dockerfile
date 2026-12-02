# syntax=docker/dockerfile:1

# Shared slim base: small Debian image with only the Python runtime.
FROM python:3.11-slim AS base
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

# Builder: install dependencies into an isolated venv so the runtime
# stage can copy them without pip, build tools or the pip cache.
FROM base AS builder
RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Runtime: venv + app code only, running as a non-root user.
FROM base AS runtime
RUN useradd --uid 10001 --no-create-home --shell /usr/sbin/nologin app
COPY --from=builder /opt/venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"
WORKDIR /srv
COPY app/ ./app/
USER 10001

FROM runtime AS audit
CMD ["python", "-m", "app.audit_service.main"]

# Last stage is the default target when --target is not given.
FROM runtime AS reservation
EXPOSE 8000
CMD ["uvicorn", "app.reservation_service.main:app", "--host", "0.0.0.0", "--port", "8000"]
