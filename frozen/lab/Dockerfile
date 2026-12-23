FROM python:3.12-slim-bookworm
RUN apt-get update && apt-get install -y --no-install-recommends postgresql-15 && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir "psycopg[binary]==3.3.10" "psutil==7.2.2"
ENV PGBIN=/usr/lib/postgresql/15/bin
COPY lab/run.py /lab/run.py
COPY lab/pair.py /lab/pair.py
COPY lab/process_owner.py lab/observe.py /lab/
USER postgres
ENTRYPOINT ["python", "-B", "/lab/run.py"]
