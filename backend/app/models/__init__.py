"""
SQLAlchemy ORM models — re-exported here so that ``Base.metadata`` picks up
every table when Alembic (or any other tool) imports ``app.models``.
"""

from app.models.user import (  # noqa: F401
    User,
    Role,
    Permission,
    RolePermission,
    UserRole,
    EmailOtp,
    PasswordResetToken,
    UserSession,
)
from app.models.organization import Organization, UserOrganization  # noqa: F401
from app.models.asset import Asset, Sensor, UserAssetAccess  # noqa: F401
from app.models.data import (  # noqa: F401
    DataBatch,
    IngestionLog,
    OverallMeasurement,
    SpectraMeasurement,
    TimeWaveformMetadata,
    TimeWaveformData,
)
from app.models.analysis import (  # noqa: F401
    AnalysisSession,
    DerivedFeature,
    FaultDiagnosis,
    BearingAssessment,
)
from app.models.report import Report  # noqa: F401
from app.models.ai import (  # noqa: F401
    AiDocument,
    AiSession,
    AiMessage,
    MlModel,
    MlPrediction,
)
from app.models.audit import AuditLog  # noqa: F401
from app.models.notification import Notification  # noqa: F401
from app.models.preference import UserPreference  # noqa: F401
from app.models.subscription import PlatformSubscription, ActivationCode  # noqa: F401
