"""Import every model so Base.metadata is complete (used by Alembic and tests)."""
from app.models.alert import Alert
from app.models.audit_log import AuditLog
from app.models.budget import BudgetAllocation
from app.models.dataset import Dataset
from app.models.expenditure import Expenditure
from app.models.facility import FacilityStatistic, HealthFacility
from app.models.health_indicator import HealthIndicator
from app.models.ingestion_job import IngestionJob, RejectedRecord, SyncLock
from app.models.region import Region
from app.models.user import User

__all__ = [
    "Alert",
    "AuditLog",
    "BudgetAllocation",
    "Dataset",
    "Expenditure",
    "FacilityStatistic",
    "HealthFacility",
    "HealthIndicator",
    "IngestionJob",
    "RejectedRecord",
    "SyncLock",
    "Region",
    "User",
]
