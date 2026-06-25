from sqlalchemy import create_engine, Column, String, Integer, Float, DateTime, Enum as SAEnum
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
from datetime import datetime, timezone
from enum import Enum
import os

DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://parking:parking@localhost:5432/parking")

engine = create_engine(DATABASE_URL)
SessionLocal = sessionmaker(bind=engine)
Base = declarative_base()

class EventType(str, Enum):
    entry = "entry"
    exit = "exit"

class ParkingEvent(Base):
    __tablename__ = "parking_events"

    id = Column(Integer, primary_key=True)
    plate = Column(String, nullable=False)
    spot_id = Column(String, nullable=False)
    event_type = Column(SAEnum(EventType), nullable=False)
    timestamp = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    fee = Column(Float, nullable=True)  # wypełniane tylko przy exit


def init_db():
    Base.metadata.create_all(engine)