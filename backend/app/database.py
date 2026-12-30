import os

from sqlalchemy import create_engine

# "db" is the database service name in docker-compose.yml
URL = os.getenv("DATABASE_URL", "postgresql+psycopg://app:localdevonly@db:5432/food")
engine = create_engine(URL, pool_pre_ping=True)
