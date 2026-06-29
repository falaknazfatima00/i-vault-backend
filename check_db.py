import asyncio
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy import text

async def main():
    engine = create_async_engine('postgresql+asyncpg://ivault_app:dev_app_pass@db/ivault_db')
    async with engine.connect() as conn:
        r = await conn.execute(text("SELECT tablename FROM pg_tables WHERE schemaname='public'"))
        print("=== TABLES ===")
        for d in r.fetchall():
            print(d[0])
        
        r = await conn.execute(text("SELECT * FROM users LIMIT 5"))
        print("\n=== USERS ===")
        for d in r.fetchall():
            print(d)
        
        r = await conn.execute(text("SELECT column_name FROM information_schema.columns WHERE table_name='user_devices' ORDER BY ordinal_position"))
        print("\n=== user_devices columns ===")
        for d in r.fetchall():
            print(d[0])
            
        r = await conn.execute(text("SELECT * FROM user_devices LIMIT 5"))
        print("\n=== USER_DEVICES ===")
        for d in r.fetchall():
            print(d)
    await engine.dispose()

asyncio.run(main())
