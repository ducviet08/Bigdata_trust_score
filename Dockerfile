FROM node:22-alpine AS frontend
WORKDIR /ui
RUN npm install --no-audit --no-fund react@18.3.1 react-dom@18.3.1 esbuild@0.25.12
COPY frontend/ .
RUN ./node_modules/.bin/esbuild main.jsx --bundle --minify --outfile=static/portal.js

FROM apache/spark:3.5.5-python3
USER root
RUN python3 -m pip install --no-cache-dir streamlit==1.40.1 psycopg2-binary==2.9.10 PyYAML==6.0.2
ENV PYTHONPATH=/opt/spark/python:/opt/spark/python/lib/py4j-0.10.9.7-src.zip SPARK_LOCAL_IP=127.0.0.1
RUN python3 -m pip install --no-cache-dir fastapi==0.115.12 uvicorn==0.33.0
WORKDIR /app
COPY *.py *.yaml ./
USER 185
COPY --from=frontend /ui/static /app/static
CMD ["sh", "-c", "exec python3 -m uvicorn portal:app --host 0.0.0.0 --port \"${PORT:-8501}\""]
