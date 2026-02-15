FROM apache/superset:latest

USER root

# Bake in postgres driver so SQLAlchemy can load `postgresql+psycopg2` reliably.
RUN /app/.venv/bin/python -m ensurepip --upgrade \
    && /app/.venv/bin/python -m pip install --no-cache-dir psycopg2-binary

USER superset
