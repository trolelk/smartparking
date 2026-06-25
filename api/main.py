from fastapi import FastAPI, Depends, HTTPException
from datetime import datetime, timezone
from contextlib import asynccontextmanager
from models import EntryRequest, ExitRequest, ParkingEventResponse, StatusResponse
from database import init_db, ParkingEvent, EventType, SessionLocal
import math
import redis
import json
import os

REDIS_HOST = os.getenv("REDIS_HOST", "localhost")
PARKING_RATE = int(os.getenv("PARKING_RATE", "2"))
r = redis.Redis(host=REDIS_HOST, port=6379)

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()



@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield

app = FastAPI(title="SmartParking API", lifespan=lifespan)

@app.get("/health")
def health():
    return {"status": "ok"}

@app.post("/entry", response_model=ParkingEventResponse)
def entry_p(request: EntryRequest, db = Depends(get_db)):

    on_parking = db.query(ParkingEvent).order_by(
        ParkingEvent.id.desc()
    ).filter(
        ParkingEvent.plate == request.plate,
        ParkingEvent.spot_id == request.spot_id,
    ).first()

    if on_parking is not None and on_parking.event_type == EventType.entry:
        raise HTTPException(status_code=400, detail="Auto już jest na parkingu")

    event = ParkingEvent(
        plate=request.plate,
        spot_id=request.spot_id,
        event_type=EventType.entry,
    )
    db.add(event)
    db.commit()
    db.refresh(event)

    r.lpush("parking_events", json.dumps({
        "event_id": event.id,
        "plate": event.plate,
        "spot_id": event.spot_id,
        "event_type": event.event_type.value
    }))

    return event
@app.post("/exit", response_model=ParkingEventResponse)
def exit_p(request: ExitRequest, db = Depends(get_db)):

    on_parking = db.query(ParkingEvent).order_by(
        ParkingEvent.id.desc()
    ).filter(
        ParkingEvent.plate == request.plate,
        ParkingEvent.spot_id == request.spot_id,
    ).first()

    if on_parking is None:
        raise HTTPException(status_code=400, detail="Parking event not found")

    if on_parking.event_type != EventType.entry:
        raise HTTPException(status_code=400, detail="Nie ma samochodu na parkingu")


    entry_time = on_parking.timestamp

    exit_time = datetime.now(timezone.utc)
    duration = exit_time - entry_time
    hours = duration.total_seconds() / 3600
    parking_fee = math.ceil(hours * PARKING_RATE)

    event = ParkingEvent(
        plate=request.plate,
        spot_id=request.spot_id,
        event_type=EventType.exit,
        fee=parking_fee,
    )

    db.add(event)
    db.commit()
    db.refresh(event)

    r.lpush("parking_events", json.dumps({
        "event_id": event.id,
        "plate": event.plate,
        "spot_id": event.spot_id,
        "event_type": event.event_type.value
    }))
    return event

@app.get("/status", response_model=StatusResponse)
def status(db = Depends(get_db)):
    today = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)

    total_entries = db.query(ParkingEvent).filter(
        ParkingEvent.event_type == EventType.entry,
        ParkingEvent.timestamp >= today,
    ).count()

    total_exits = db.query(ParkingEvent).filter(
        ParkingEvent.event_type == EventType.exit,
        ParkingEvent.timestamp >= today,
    ).count()

    cars_parked = total_entries - total_exits

    status_p = StatusResponse(
        current_vehicles=cars_parked,
        total_entries_today=total_entries,
        total_exits_today=total_exits,
    )

    return status_p