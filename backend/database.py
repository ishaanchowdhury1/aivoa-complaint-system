"""
database.py
-----------
Sets up the database connection and the Complaint table using SQLAlchemy.

SQLAlchemy lets us write the code once and swap databases by changing only
the connection URL. For the mandatory stack, set DATABASE_URL to your Postgres
(or MySQL) URL in the .env file. If it's blank, we fall back to a local SQLite
file (aivoa.db) so you can run everything with zero setup while developing.
"""
import os
import datetime
from sqlalchemy import create_engine, Column, Integer, String, Text, DateTime
from sqlalchemy.orm import declarative_base, sessionmaker
from sqlalchemy.pool import StaticPool
from dotenv import load_dotenv

load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL") or "sqlite:///./aivoa.db"

# SQLite needs this flag; Postgres/MySQL do not.
engine_kwargs = {}
if DATABASE_URL.startswith("sqlite"):
    engine_kwargs["connect_args"] = {"check_same_thread": False}
    if DATABASE_URL == "sqlite:///:memory:":
        engine_kwargs["poolclass"] = StaticPool

engine = create_engine(DATABASE_URL, **engine_kwargs)
SessionLocal = sessionmaker(bind=engine, autoflush=False)
Base = declarative_base()


class Complaint(Base):
    """One row = one committed customer complaint (the 'QMS Ledger')."""
    __tablename__ = "complaints"

    id = Column(Integer, primary_key=True, index=True)
    complaint_source = Column(String(255))
    customer_name = Column(String(255))
    product_name = Column(String(255))
    product_strength = Column(String(255))
    batch_number = Column(String(255))
    affected_quantity = Column(String(255))
    manufacturing_date = Column(String(255))
    expiry_date = Column(String(255))
    complaint_category = Column(String(255))
    complaint_description = Column(Text)
    severity = Column(String(50))
    suggested_next_action = Column(String(255))
    initial_risk_assessment = Column(Text)
    root_cause_recommendation = Column(Text)
    capa_recommendation = Column(Text)
    status = Column(String(50), default="Committed")
    created_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.datetime.now(datetime.timezone.utc),
    )


def init_db():
    """Create the table if it doesn't exist yet."""
    Base.metadata.create_all(bind=engine)
