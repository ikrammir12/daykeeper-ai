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
