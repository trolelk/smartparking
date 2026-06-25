from pydantic import BaseModel
from datetime import datetime, timezone
from typing import Optional
from database import EventType

class EntryRequest(BaseModel):
    plate: str
    spot_id: str

class ExitRequest(BaseModel):
    plate: str
    spot_id: str

class StatusResponse(BaseModel):
    current_vehicles: int
    total_entries_today: int
    total_exits_today: int

class ParkingEventResponse(BaseModel):
    id: int
    plate: str
    spot_id: str
    event_type: EventType
    timestamp: datetime
    fee: Optional[float] = None

    class Config:
        from_attributes = True