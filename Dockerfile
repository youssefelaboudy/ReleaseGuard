FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd --create-home runner && mkdir /data && chown runner /data
COPY releaseguard releaseguard
COPY site site
USER runner
ENV RELEASEGUARD_DB=/data/guard.sqlite
CMD ["python","-m","uvicorn","releaseguard.api:app","--host","0.0.0.0","--port","8000"]

