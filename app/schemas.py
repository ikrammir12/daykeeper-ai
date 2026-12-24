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