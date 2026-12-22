FROM python:3.12-slim
WORKDIR /app
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 HOST=0.0.0.0 PORT=8080 PROFILE_ENGINE=duckdb TRUST_DATA=/state
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd --uid 10001 --create-home trust && install -d -o trust -g trust /state
COPY *.py industries.json ./
COPY static/ ./static/
USER trust
EXPOSE 8080
ENTRYPOINT ["python"]
CMD ["server.py"]
