from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from sqlalchemy.orm import declarative_base
import os

APP_NAME = "CampusSync"
APPDATA_DIR = os.path.join(os.getenv('APPDATA'), APP_NAME)
os.makedirs(APPDATA_DIR, exist_ok=True)

SQLITE_URL = f"sqlite+aiosqlite:///{os.path.join(APPDATA_DIR, 'timetable.db')}"

engine = create_async_engine(
    SQLITE_URL,
    echo=False,
    connect_args={"check_same_thread": False},
)

async_session_maker = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

Base = declarative_base()

async def get_db():
    async with async_session_maker() as session:
        yield session
