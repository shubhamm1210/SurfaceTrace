FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
USER 10001
ENV PYTEST_ADDOPTS="-o cache_dir=/tmp/pytest-cache"
CMD ["sh","-c","alembic upgrade head && exec uvicorn main:app --host 0.0.0.0"]
