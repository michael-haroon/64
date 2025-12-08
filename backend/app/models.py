from sqlalchemy import Column, String, DateTime, Text, JSON, Integer, Float
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.sql import func
from datetime import datetime
import uuid

Base = declarative_base()

class Job(Base):
    __tablename__ = "jobs"
    
    task_id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    name = Column(String, nullable=False)
    status = Column(String, nullable=False)  # PENDING, STARTED, PROGRESS, SUCCESS, FAILURE
    progress = Column(Float, default=0.0)
    current_block = Column(String)
    current_block_index = Column(Integer)
    total_blocks = Column(Integer)
    blocks = Column(JSON)  # Store the workflow blocks
    parameters = Column(JSON)  # Store workflow parameters
    last_state = Column(String)
    last_meta = Column(JSON)  # Latest Celery metadata
    result_path = Column(String)
    error = Column(Text)
    started_at = Column(DateTime(timezone=True))
    completed_at = Column(DateTime(timezone=True))
    failed_at = Column(DateTime(timezone=True))

class JobStep(Base):
    __tablename__ = "job_steps"
    
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    task_id = Column(String, nullable=False)  # Foreign key to Job
    step_index = Column(Integer, nullable=False)
    block_type = Column(String, nullable=False)
    block_name = Column(String, nullable=False)
    parameters = Column(JSON)  # Block parameters
    status = Column(String, nullable=False)  # STARTED, COMPLETED, FAILED
    message = Column(Text)
    started_at = Column(DateTime(timezone=True), server_default=func.now())
    completed_at = Column(DateTime(timezone=True))
    
    # Results from this step
    row_count = Column(Integer)
    columns = Column(JSON)  # List of column names
    sample_data = Column(JSON)  # Preview data (first 10 rows)
    csv_preview = Column(Text)  # CSV preview string
    error = Column(Text)
