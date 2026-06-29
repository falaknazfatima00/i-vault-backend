from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker, declarative_base
from app.core.config import settings

# Create engine with SSL if it's a cloud DB (not localhost or the docker 'db' service)
connect_args = {}
if "localhost" not in settings.ASYNC_DATABASE_URL and "@db" not in settings.ASYNC_DATABASE_URL:
    connect_args["ssl"] = True

engine = create_async_engine(settings.ASYNC_DATABASE_URL, connect_args=connect_args)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine, class_=AsyncSession, expire_on_commit=False)
Base = declarative_base()

async def get_db():
    async with SessionLocal() as session:
        yield session
