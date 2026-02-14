import os

SECRET_KEY = os.getenv("SUPERSET_SECRET_KEY", "local-dev-not-for-production")

# Keep SQL Lab practical for POC metric exploration.
SQLLAB_CTAS_NO_LIMIT = True
ROW_LIMIT = 5000
