FROM python:3.12-slim
WORKDIR /app
COPY requirements/local.txt /tmp/local.txt
RUN pip install --no-cache-dir -r /tmp/local.txt
COPY pyproject.toml README.md ./
COPY src ./src
COPY backend ./backend
RUN pip install --no-cache-dir --no-deps .
ENV INSPECTAI_DATABASE=/app/data/inspectai.sqlite PYTHONUNBUFFERED=1
EXPOSE 8002
CMD ["uvicorn","backend.app.main:app","--host","0.0.0.0","--port","8002"]
