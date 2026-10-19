import psycopg2

from app_config import AppConfig


def get_connection():
    return psycopg2.connect(
        host=AppConfig.DB_HOST,
        port=AppConfig.DB_PORT,
        dbname=AppConfig.DB_NAME,
        user=AppConfig.DB_USER,
        password=AppConfig.DB_PASSWORD
    )
