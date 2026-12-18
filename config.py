"""App settings.

The database is chosen by the DATABASE_URL environment variable, so switching
from PostgreSQL to Oracle needs no code change:

  PostgreSQL: postgresql+psycopg://finance:finance@localhost:5432/finance
  Oracle:     oracle+oracledb://finance:finance@localhost:1521/?service_name=FREEPDB1
"""
import os

DATABASE_URL = os.environ.get(
    "DATABASE_URL",
    "postgresql+psycopg://finance:finance@localhost:5432/finance",
)
