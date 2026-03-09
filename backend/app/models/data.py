"""
Raw data ingestion models: batches, logs, measurements, waveforms.
"""

import uuid

from sqlalchemy import (
    BigInteger,
    Column,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    Text,
    func,
)
from sqlalchemy.dialects.postgresql import ARRAY, UUID
from sqlalchemy.orm import relationship

from app.core.database import Base

_ASSETS_ID = "assets.id"
_USERS_ID = "users.id"
_DATA_BATCHES_ID = "data_batches.id"


class DataBatch(Base):
    __tablename__ = "data_batches"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    asset_id = Column(UUID(as_uuid=True), ForeignKey(_ASSETS_ID))
    measurement_date = Column(Date, nullable=False)
    source = Column(Text, default="MANUAL")
    created_by_user_id = Column(UUID(as_uuid=True), ForeignKey(_USERS_ID))
    overall_checksum = Column(Text)
    spectra_checksum = Column(Text)
    time_checksum = Column(Text)
    status = Column(Text, default="pending")
    record_count = Column(Integer)
    error_message = Column(Text)
    ingested_at = Column(DateTime(timezone=True), server_default=func.now())

    # Relationships
    asset = relationship("Asset")
    created_by = relationship("User")
    ingestion_logs = relationship("IngestionLog", back_populates="batch", lazy="selectin")


class IngestionLog(Base):
    __tablename__ = "ingestion_logs"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    batch_id = Column(UUID(as_uuid=True), ForeignKey(_DATA_BATCHES_ID))
    user_id = Column(UUID(as_uuid=True), ForeignKey(_USERS_ID))
    file_type = Column(Text)
    original_filename = Column(Text)
    file_size_bytes = Column(BigInteger)
    rows_parsed = Column(Integer)
    rows_inserted = Column(Integer)
    status = Column(Text)
    error_details = Column(Text)
    started_at = Column(DateTime(timezone=True), server_default=func.now())
    completed_at = Column(DateTime(timezone=True))

    # Relationships
    batch = relationship("DataBatch", back_populates="ingestion_logs")
    user = relationship("User")


class OverallMeasurement(Base):
    """TimescaleDB hypertable for scalar overall measurements."""

    __tablename__ = "overall_measurements"

    # TimescaleDB hypertables require the partitioning column in the PK.
    # We use a composite key of (time, asset_id) here for ORM convenience.
    time = Column(DateTime(timezone=True), primary_key=True, nullable=False)
    asset_id = Column(UUID(as_uuid=True), primary_key=True, nullable=False)
    sensor_id = Column(UUID(as_uuid=True))
    channel = Column(Integer)
    detection = Column(Text)
    value = Column(Float)
    unit = Column(Text)
    batch_id = Column(UUID(as_uuid=True), ForeignKey(_DATA_BATCHES_ID))


class SpectraMeasurement(Base):
    """TimescaleDB hypertable for spectral data."""

    __tablename__ = "spectra_measurements"

    time = Column(DateTime(timezone=True), primary_key=True, nullable=False)
    asset_id = Column(UUID(as_uuid=True), primary_key=True, nullable=False)
    sensor_id = Column(UUID(as_uuid=True))
    channel = Column(Integer)
    frequency_hz = Column(Float, primary_key=True)
    amplitude = Column(Float)
    batch_id = Column(UUID(as_uuid=True), ForeignKey(_DATA_BATCHES_ID))


class TimeWaveformMetadata(Base):
    __tablename__ = "time_waveform_metadata"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    asset_id = Column(UUID(as_uuid=True), ForeignKey(_ASSETS_ID), index=True)
    sensor_id = Column(UUID(as_uuid=True), ForeignKey("sensors.id"))
    channel = Column(Integer)
    timestamp = Column(DateTime(timezone=True), index=True)
    samples = Column(Integer)
    sampling_rate_hz = Column(Float)
    max_time = Column(Float)
    data_type = Column(Text)
    unit = Column(Text)
    batch_id = Column(UUID(as_uuid=True), ForeignKey(_DATA_BATCHES_ID), index=True)
    checksum = Column(Text)

    # Relationships
    asset = relationship("Asset")
    sensor = relationship("Sensor")
    waveform_data = relationship("TimeWaveformData", back_populates="waveform_meta", uselist=False)


class TimeWaveformData(Base):
    __tablename__ = "time_waveform_data"

    waveform_id = Column(
        UUID(as_uuid=True),
        ForeignKey("time_waveform_metadata.id"),
        primary_key=True,
    )
    signal = Column(ARRAY(Float))

    # Relationships
    waveform_meta = relationship("TimeWaveformMetadata", back_populates="waveform_data")
