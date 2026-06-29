import sys
sys.path.insert(0, "/app")

from passlib.context import CryptContext
import psycopg2

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
new_hash = pwd_context.hash("admin123")
print(f"New hash: {new_hash}")

conn = psycopg2.connect("postgresql://ivault_app:dev_app_pass@db/ivault_db")
cur = conn.cursor()
cur.execute("UPDATE users SET password_hash = %s WHERE email = 'admin@prosteel.com'", (new_hash,))
conn.commit()

cur.execute("SELECT password_hash FROM users WHERE email = 'admin@prosteel.com'")
row = cur.fetchone()
print(f"Stored: {row[0][:30]}...")

cur.close()
conn.close()
print("Done!")
