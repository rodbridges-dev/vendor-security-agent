import os

import psycopg
from dotenv import load_dotenv

load_dotenv()

database_url = os.environ["TEST_DATABASE_URL"]


def test_database_connection():
    with psycopg.connect(database_url) as connection, connection.cursor() as cursor:
        cursor.execute("SELECT 1;")
        result = cursor.fetchone()

    assert result == (1,)
