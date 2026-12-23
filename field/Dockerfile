FROM python:3.12-slim-bookworm
RUN pip install --no-cache-dir "psycopg[binary]==3.3.10"
COPY holder.py /holder.py
USER 65532:65532
ENTRYPOINT ["python","-B","/holder.py"]
