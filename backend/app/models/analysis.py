"""
Analysis & computation models: sessions, derived features, fault diagnosis, bearing assessments.
"""

import uuid

from sqlalchemy import Column, DateTime, Float, ForeignKey, Integer, Text, func
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import relationship

from app.core.database import Base

_ANALYSIS_SESSIONS_ID = "analysis_sessions.id"
_ASSETS_ID = "assets.id"
_DATA_BATCHES_ID = "data_batches.id"
_USERS_ID = "users.id"


class AnalysisSession(Base):
    __tablename__ = "analysis_sessions"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    asset_id = Column(UUID(as_uuid=True), ForeignKey(_ASSETS_ID), index=True)
    batch_id = Column(UUID(as_uuid=True), ForeignKey(_DATA_BATCHES_ID), index=True)
    started_by_user_id = Column(UUID(as_uuid=True), ForeignKey(_USERS_ID))
    analysis_type = Column(Text)
    status = Column(Text, default="pending")
    algorithm_version = Column(Text)
    config = Column(JSONB)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    completed_at = Column(DateTime(timezone=True))

    # Relationships
    asset = relationship("Asset", lazy="selectin")
    batch = relationship("DataBatch", lazy="selectin")
    started_by = relationship("User", lazy="selectin")
    derived_features = relationship("DerivedFeature", back_populates="analysis_session", lazy="selectin")
    fault_diagnoses = relationship("FaultDiagnosis", back_populates="analysis_session", lazy="selectin")
    bearing_assessments = relationship("BearingAssessment", back_populates="analysis_session", lazy="selectin")


class DerivedFeature(Base):
    __tablename__ = "derived_features"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    analysis_session_id = Column(
        UUID(as_uuid=True), ForeignKey(_ANALYSIS_SESSIONS_ID), index=True
    )
    feature_name = Column(Text)
    feature_value = Column(Float)
    unit = Column(Text)
    metadata_ = Column("metadata", JSONB)

    # Relationships
    analysis_session = relationship("AnalysisSession", back_populates="derived_features")


class FaultDiagnosis(Base):
    __tablename__ = "fault_diagnosis"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    analysis_session_id = Column(
        UUID(as_uuid=True), ForeignKey(_ANALYSIS_SESSIONS_ID), index=True
    )
    fault_code = Column(Text)
    severity_level = Column(Integer)
    score = Column(Float)
    recommendation = Column(Text)
    details = Column(JSONB)

    # Relationships
    analysis_session = relationship("AnalysisSession", back_populates="fault_diagnoses")


class BearingAssessment(Base):
    __tablename__ = "bearing_assessments"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    analysis_session_id = Column(
        UUID(as_uuid=True), ForeignKey(_ANALYSIS_SESSIONS_ID), index=True
    )
    drive_end = Column(Text)
    overall_score = Column(Float)
    condition_stage = Column(Integer)
    condition_label = Column(Text)
    parameters = Column(JSONB)
    recommendation = Column(Text)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    # Relationships
    analysis_session = relationship("AnalysisSession", back_populates="bearing_assessments")
