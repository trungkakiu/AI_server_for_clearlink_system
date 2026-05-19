from sqlalchemy import text
from app.database import SessionLocal

db = SessionLocal()

try:
    result = db.execute(text("""
        SELECT *
        FROM company_behavior_baseline
        LIMIT 1
    """))
    
    print(result.mappings().all())

finally:
    db.close()