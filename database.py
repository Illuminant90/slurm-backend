import os

from dotenv import load_dotenv
from sqlalchemy import URL, create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker


# Загружаем настройки подключения из файла .env.
load_dotenv()

# Формируем адрес подключения к PostgreSQL из переменных окружения.
DATABASE_URL = URL.create(
    drivername="postgresql+psycopg",
    username=os.getenv("POSTGRES_USER"),
    password=os.getenv("POSTGRES_PASSWORD"),
    host="localhost",
    port=5432,
    database=os.getenv("POSTGRES_DB"),
)

# Создаём движок SQLAlchemy для подключения к базе данных.
engine = create_engine(DATABASE_URL)

# Фабрика сессий для работы с базой данных.
SessionLocal = sessionmaker(
    bind=engine,
    autoflush=False,
    autocommit=False,
)


# Базовый класс, от которого наследуются модели таблиц.
class Base(DeclarativeBase):
    pass


def get_db():
    """Создаёт сессию БД и закрывает её после завершения запроса."""

    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()