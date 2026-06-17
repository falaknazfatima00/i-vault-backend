import asyncio
import sys
from sqlalchemy import text
from app.db.session import engine
from app.core.config import settings

async def test_connection():
    print(f"--- i-Vault DB Connection Test ---")
    print(f"Targeting: {settings.ASYNC_DATABASE_URL.split('@')[-1]}") # Hide credentials
    
    try:
        async with engine.connect() as conn:
            # Try a simple query
            result = await conn.execute(text("SELECT 1"))
            val = result.scalar()
            
            if val == 1:
                print("\n" + "="*30)
                print("✅ SUCCESS: Connected to Neon DB!")
                print("="*30 + "\n")
            else:
                print(f"⚠️ Unexpected result: {val}")
                
    except Exception as e:
        print("\n" + "!"*30)
        print(f"❌ FAILED: Could not connect to database.")
        print(f"Error Details: {e}")
        print("!"*30 + "\n")
        sys.exit(1)

if __name__ == "__main__":
    asyncio.run(test_connection())
