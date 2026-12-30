"""Pydantic request and response models used by the API."""

from pydantic import BaseModel, Field, field_validator


class ChatRequest(BaseModel):
    # The user must send non-empty text. The maximum prevents huge requests.
    text: str = Field(min_length=1, max_length=4000)

    @field_validator("text")
    @classmethod
    def strip_and_check_text(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Text cannot be empty or only spaces.")
        return value


class ChatResponse(BaseModel):
    response: str


class VoiceResponse(BaseModel):
    user_text: str
    response: str


class AudioTranscriptionResponse(BaseModel):
    transcript: str
    model: str

# ==============================
# NOTE REQUEST SCHEMAS
# ==============================

# Request body for creating a note
class NoteCreateRequest(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    content: str = Field(min_length=1)

    @field_validator("title", "content")
    @classmethod
    def validate_text(cls, value: str) -> str:
        value = value.strip()

        if not value:
            raise ValueError("Field cannot be empty")

        return value


# Request body for updating a note
class NoteUpdateRequest(BaseModel):
    title: str | None = Field(default=None, max_length=200)
    content: str | None = None

    @field_validator("title", "content")
    @classmethod
    def validate_optional_text(cls, value: str | None):
        if value is None:
            return value

        value = value.strip()

        if not value:
            raise ValueError("Field cannot be empty")

        return value


# ==============================
# SAVED MEMORY REQUEST SCHEMAS
# ==============================

# Request body for explicitly saving a memory
class MemoryCreateRequest(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    content: str = Field(min_length=1)
    category: str | None = Field(default=None, max_length=100)

    @field_validator("title", "content")
    @classmethod
    def validate_text(cls, value: str) -> str:
        value = value.strip()

        if not value:
            raise ValueError("Field cannot be empty")

        return value

    @field_validator("category")
    @classmethod
    def validate_category(cls, value: str | None):
        if value is None:
            return value

        return value.strip() or None


# Request body for updating a saved memory
class MemoryUpdateRequest(BaseModel):
    title: str | None = Field(default=None, max_length=200)
    content: str | None = None
    category: str | None = Field(default=None, max_length=100)

    @field_validator("title", "content")
    @classmethod
    def validate_optional_text(cls, value: str | None):
        if value is None:
            return value

        value = value.strip()

        if not value:
            raise ValueError("Field cannot be empty")

        return value

    @field_validator("category")
    @classmethod
    def validate_category(cls, value: str | None):
        if value is None:
            return value

        return value.strip() or None



# ==============================
# CONVERSATION REQUEST SCHEMAS
# ==============================

# Request body for creating a conversation
class ConversationCreateRequest(BaseModel):

    title: str | None = Field(default=None, max_length=200)

    @field_validator("title")
    @classmethod
    def validate_title(cls, value: str | None):
        if value is None:
            return value

        value = value.strip()

        if not value:
            raise ValueError("Title cannot be empty")

        return value


# Request body for updating a conversation title
class ConversationUpdateRequest(BaseModel):

    title: str = Field(min_length=1, max_length=200)

    @field_validator("title")
    @classmethod
    def validate_title(cls, value: str):
        value = value.strip()

        if not value:
            raise ValueError("Title cannot be empty")

        return value


# ==============================
# MESSAGE REQUEST SCHEMAS
# ==============================

# Request body for creating a message
class MessageCreateRequest(BaseModel):

    role: str = Field(min_length=1, max_length=20)
    content: str = Field(min_length=1)

    @field_validator("role")
    @classmethod
    def validate_role(cls, value: str):
        value = value.strip().lower()

        if value not in {"user", "assistant"}:
            raise ValueError("Role must be user or assistant")

        return value

    @field_validator("content")
    @classmethod
    def validate_content(cls, value: str):
        value = value.strip()

        if not value:
            raise ValueError("Message content cannot be empty")

        return value


# Request body for updating a message
class MessageUpdateRequest(BaseModel):

    content: str = Field(min_length=1)

    @field_validator("content")
    @classmethod
    def validate_content(cls, value: str):
        value = value.strip()

        if not value:
            raise ValueError("Message content cannot be empty")

        return value


# =====================================
# PRODUCTIVITY: TASK SCHEMAS
# =====================================

from datetime import datetime, date
from typing import Literal


class TaskCreateRequest(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    description: str | None = None
    due_at: datetime | None = None
    priority: Literal["low", "medium", "high"] = "medium"
    category: str | None = Field(default=None, max_length=100)

    @field_validator("title")
    @classmethod
    def validate_title(cls, value):
        value = value.strip()
        if not value:
            raise ValueError("Title cannot be empty")
        return value


class TaskUpdateRequest(BaseModel):
    progress: int | None = Field(default=None, ge=0, le=100)
    status: Literal["pending", "in_progress", "completed"] | None = None
    title: str | None = Field(default=None, max_length=200)
    description: str | None = None
    due_at: datetime | None = None
    priority: Literal["low", "medium", "high"] | None = None
    category: str | None = Field(default=None, max_length=100)

    @field_validator("title")
    @classmethod
    def validate_title(cls, value):
        if value is not None:
            value = value.strip()
            if not value:
                raise ValueError("Title cannot be empty")
        return value


class TaskPartialRequest(BaseModel):
    note: str = Field(min_length=1)
    duration_minutes: int | None = Field(default=None, gt=0)


class TaskPostponeRequest(BaseModel):
    new_due_at: datetime


# =====================================
# PRODUCTIVITY: GOAL SCHEMAS
# =====================================

class GoalCreateRequest(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    description: str | None = None
    target_date: date | None = None


class GoalUpdateRequest(BaseModel):
    title: str | None = Field(default=None, max_length=200)
    description: str | None = None
    target_date: date | None = None
    status: Literal["active", "completed", "paused", "cancelled"] | None = None


# =====================================
# PRODUCTIVITY: MILESTONE SCHEMAS
# =====================================

class MilestoneCreateRequest(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    target_date: date | None = None


class MilestoneUpdateRequest(BaseModel):
    title: str | None = Field(default=None, max_length=200)
    target_date: date | None = None
    status: Literal["pending", "in_progress", "completed"] | None = None
    completed_at: datetime | None = None


# =====================================
# PRODUCTIVITY: GOAL PROGRESS SCHEMAS
# =====================================

class GoalProgressRequest(BaseModel):
    progress_value: float = Field(ge=0, le=100)
    note: str | None = None


# =====================================
# PRODUCTIVITY: SCHEDULE SCHEMAS
# =====================================

class ScheduleCreateRequest(BaseModel):
    task_id: int
    planned_start: datetime
    planned_end: datetime


# =====================================
# PRODUCTIVITY: DAILY LOG SCHEMAS
# =====================================

class DailyLogCreateRequest(BaseModel):
    activity: str = Field(min_length=1, max_length=200)
    activity_date: date
    duration_minutes: int | None = Field(default=None, gt=0)
    related_task_id: int | None = None
    notes: str | None = None


# =====================================
# NATURAL LANGUAGE TASK EXTRACTION
# =====================================

class TaskExtractionRequest(BaseModel):
    text: str = Field(min_length=1, max_length=2000)


class TaskExtraction(BaseModel):
    title: str = Field(description="Short, clear task title")
    description: str | None = None

    due_at: datetime | None = Field(
        default=None,
        description="Timezone-aware ISO datetime, or null if no deadline"
    )

    priority: Literal["low", "medium", "high"] = "medium"
    category: str | None = None

    needs_clarification: bool = False
    clarification_question: str | None = None

    @field_validator("title")
    @classmethod
    def validate_title(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Task title cannot be empty")
        return value

    @field_validator("due_at")
    @classmethod
    def validate_due_at(cls, value: datetime | None):
        if value is not None and value.tzinfo is None:
            raise ValueError("Due date must include a timezone")
        return value



class ScheduleProposalRequest(BaseModel):
    available_start: datetime
    available_end: datetime
    task_duration_minutes: int = Field(
        default=60,
        ge=15,
        le=240
    )

    @field_validator("available_start", "available_end")
    @classmethod
    def validate_timezone(cls, value):
        if value.tzinfo is None:
            raise ValueError("Timezone information is required")
        return value
# =====================================
# REMINDER ENGINE
# =====================================

from datetime import time
from typing import Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


class ReminderCreateRequest(BaseModel):
    category: Literal["personal", "study", "work", "health", "other"] = "other"
    title: str = Field(min_length=1, max_length=200)
    due_at: datetime
    message: str | None = None
    timezone: str | None = None
    recurrence_rule: str | None = None
    channel: Literal["desktop", "console", "in_app", "voice", "email"] | None = None

    @field_validator("title")
    @classmethod
    def clean_reminder_title(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Reminder title cannot be empty")
        return value

    @field_validator("due_at")
    @classmethod
    def reminder_due_at_must_be_aware(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("due_at must include timezone information")
        return value

    @field_validator("timezone")
    @classmethod
    def validate_reminder_timezone(cls, value: str | None) -> str | None:
        if value is None:
            return value
        try:
            ZoneInfo(value)
        except (ZoneInfoNotFoundError, ValueError) as error:
            raise ValueError("timezone must be a valid IANA timezone") from error
        return value


class ReminderUpdateRequest(BaseModel):
    category: Literal["personal", "study", "work", "health", "other"] | None = None
    title: str | None = Field(default=None, min_length=1, max_length=200)
    message: str | None = None
    due_at: datetime | None = None
    timezone: str | None = None
    recurrence_rule: str | None = None
    channel: Literal["desktop", "console", "in_app", "voice", "email"] | None = None

    @field_validator("title")
    @classmethod
    def clean_optional_reminder_title(cls, value: str | None):
        if value is None:
            return value
        value = value.strip()
        if not value:
            raise ValueError("Reminder title cannot be empty")
        return value

    @field_validator("due_at")
    @classmethod
    def optional_reminder_due_at_must_be_aware(cls, value):
        if value is not None and (value.tzinfo is None or value.utcoffset() is None):
            raise ValueError("due_at must include timezone information")
        return value

    @field_validator("timezone")
    @classmethod
    def validate_optional_reminder_timezone(cls, value):
        if value is None:
            return value
        try:
            ZoneInfo(value)
        except (ZoneInfoNotFoundError, ValueError) as error:
            raise ValueError("timezone must be a valid IANA timezone") from error
        return value


class ReminderFromTextRequest(BaseModel):
    text: str = Field(min_length=1, max_length=2000)

    @field_validator("text")
    @classmethod
    def clean_reminder_text(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Reminder text cannot be empty")
        return value


class ReminderSnoozeRequest(BaseModel):
    minutes: int = Field(gt=0, le=10080)


class ReminderSettingsUpdateRequest(BaseModel):
    timezone: str | None = None
    default_channel: Literal["desktop", "console", "in_app", "voice", "email"] | None = None
    quiet_hours_enabled: bool | None = None
    quiet_hours_start: time | None = None
    quiet_hours_end: time | None = None

    @field_validator("timezone")
    @classmethod
    def validate_settings_timezone(cls, value):
        if value is None:
            return value
        try:
            ZoneInfo(value)
        except (ZoneInfoNotFoundError, ValueError) as error:
            raise ValueError("timezone must be a valid IANA timezone") from error
        return value


class ReminderExtraction(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    message: str | None = None
    due_at: datetime | None = None
    timezone: str = "Asia/Karachi"
    recurrence_rule: str | None = None
    needs_clarification: bool = False
    clarification_question: str | None = None

    @field_validator("title")
    @classmethod
    def clean_extracted_reminder_title(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Reminder title cannot be empty")
        return value

    @field_validator("due_at")
    @classmethod
    def extracted_due_at_must_be_aware(cls, value):
        if value is not None and (value.tzinfo is None or value.utcoffset() is None):
            raise ValueError("Extracted due_at must include timezone information")
        return value

    @field_validator("timezone")
    @classmethod
    def validate_extracted_timezone(cls, value):
        try:
            ZoneInfo(value)
        except (ZoneInfoNotFoundError, ValueError) as error:
            raise ValueError("timezone must be a valid IANA timezone") from error
        return value


# ==============================
# PHASE 5: PERSONAL KNOWLEDGE BASE / RAG
# ==============================

class ConversationKnowledgeBaseRequest(BaseModel):
    include_in_knowledge_base: bool


class KnowledgeBaseSearchRequest(BaseModel):
    query: str = Field(min_length=1, max_length=2000)
    top_k: int = Field(default=5, ge=1, le=10)
    source_type: Literal["document", "note", "conversation"] | None = None

    @field_validator("query")
    @classmethod
    def validate_knowledge_query(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Search query cannot be empty")
        return value


class KnowledgeBaseAskRequest(KnowledgeBaseSearchRequest):
    pass


# =====================================
# PHASE 6: LANGGRAPH ORCHESTRATION
# =====================================

class OrchestrationRequest(BaseModel):
    text: str = Field(min_length=1, max_length=4000)
    conversation_id: int | None = Field(default=None, gt=0)

    @field_validator("text")
    @classmethod
    def validate_orchestration_text(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Request text cannot be empty")
        return value


class OrchestrationResumeRequest(BaseModel):
    response: str = Field(min_length=1, max_length=2000)

    @field_validator("response")
    @classmethod
    def validate_orchestration_response(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Clarification response cannot be empty")
        return value


# =====================================
# PHASE 7: RESEARCH AUTOMATION
# =====================================

class ResearchCreateRequest(BaseModel):
    query: str = Field(min_length=10, max_length=2000)
    conversation_id: int | None = Field(default=None, gt=0)
    max_sources: int = Field(default=8, ge=3, le=15)
    include_web: bool = True
    include_academic: bool = True
    require_approval: bool = True

    @field_validator("query")
    @classmethod
    def validate_research_query(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Research question cannot be empty")
        return value

    @field_validator("include_academic")
    @classmethod
    def validate_research_sources(cls, value: bool, info):
        include_web = info.data.get("include_web", True)
        if not include_web and not value:
            raise ValueError("Enable at least one research source type")
        return value


class ResearchApprovalRequest(BaseModel):
    approved: bool


# =====================================
# PHASE 9: HUMAN APPROVAL AND NOTIFICATIONS
# =====================================

from typing import Literal
from datetime import datetime


class ApprovalDecisionRequest(BaseModel):
    decision: Literal["approve", "reject", "edit_requested"]
    note: str | None = Field(default=None, max_length=1000)


class ApprovalEditRequest(BaseModel):
    payload: dict
    note: str | None = Field(default=None, max_length=1000)


class BulkRescheduleApprovalRequest(BaseModel):
    changes: list[dict] = Field(min_length=1, max_length=20)
    conversation_id: int | None = Field(default=None, gt=0)

    @field_validator("changes")
    @classmethod
    def validate_reschedule_changes(cls, value):
        for item in value:
            if not isinstance(item, dict):
                raise ValueError("Each reminder change must be an object.")
            reminder_id = item.get("reminder_id")
            due_at = item.get("due_at")
            if not isinstance(reminder_id, int) or reminder_id <= 0:
                raise ValueError("Each reminder change needs a positive reminder_id.")
            if not isinstance(due_at, str) or not due_at.strip():
                raise ValueError("Each reminder change needs an ISO due_at value.")
        return value


class NotificationPreferencesUpdateRequest(BaseModel):
    notifications_enabled: bool | None = None
    in_app_enabled: bool | None = None
    reminders_enabled: bool | None = None
    research_enabled: bool | None = None
    approvals_enabled: bool | None = None

    @field_validator(
        "notifications_enabled", "in_app_enabled", "reminders_enabled",
        "research_enabled", "approvals_enabled"
    )
    @classmethod
    def validate_preference_values(cls, value):
        return value
