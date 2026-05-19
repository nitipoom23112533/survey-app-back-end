import uuid
from datetime import datetime
from sqlalchemy import Column, String, DateTime, Integer, Text, JSON
from app.core.database import Base


class Job(Base):
    __tablename__ = "jobs"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    status = Column(String, default="pending")  # pending | processing | done | failed
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # input
    total_files = Column(Integer, default=0)
    file_names = Column(JSON, default=list)  # list of original filenames

    # progress
    processed_files = Column(Integer, default=0)
    current_file = Column(String, default="")
    log_messages = Column(JSON, default=list)  # list of {time, msg, level}

    # output
    output_path = Column(String, default="")
    error_message = Column(Text, default="")
    result_preview = Column(JSON, default=list)  # first 5 rows for preview
