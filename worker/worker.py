import redis
import json
import time
import os
from database import SessionLocal, ParkingEvent, EventType

REDIS_HOST = os.getenv("REDIS_HOST", "localhost")

r = redis.Redis(host=REDIS_HOST, port=6379)

print(f"Worker startuje, łączę się z Redis: {REDIS_HOST}")


while True:
    try:
        result = r.brpop("parking_events", timeout=5)
    except redis.exceptions.TimeoutError:
        continue

    if result is None:
        continue

    db = SessionLocal()
    try:
        data = json.loads(result[1])
        print(f"Przetwarzam zdarzenie: {data['event_type']} - auto {data['plate']} miejsce {data['spot_id']}")
        time.sleep(5)
        print("skończono")
    finally:
        db.close()