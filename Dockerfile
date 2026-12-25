FROM python:3.13-slim
WORKDIR /srv
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app ./app
RUN useradd -r -u 10001 appuser
USER 10001
ENV OTEL_SDK_DISABLED=true OTEL_SERVICE_NAME=todo OTEL_METRICS_EXPORTER=none OTEL_LOGS_EXPORTER=none
EXPOSE 8000
CMD ["opentelemetry-instrument", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--no-access-log"]
