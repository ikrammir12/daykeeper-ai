# Register all models with SQLAlchemy metadata
from app.models.user_preferences import UserPreferences  # noqa: F401
from app.models.user import User
from app.models.document import Document
from app.models.note import Note
from app.models.saved_memory import SavedMemory
from app.models.conversation_session import ConversationSession
from app.models.message import Message
from app.models.task import Task
from app.models.goal import Goal
from app.models.milestone import Milestone
from app.models.goal_progress_event import GoalProgressEvent
from app.models.schedule_entry import ScheduleEntry
from app.models.daily_log import DailyLog
from app.models.reminder import Reminder
from app.models.reminder_settings import ReminderSettings
from app.models.notification_delivery import NotificationDelivery

from app.models.research_job import ResearchJob, ResearchSource, ResearchEvidence

from app.models.approval_request import ApprovalRequest
from app.models.approval_audit_log import ApprovalAuditLog
from app.models.in_app_notification import InAppNotification
from app.models.notification_preferences import NotificationPreferences
