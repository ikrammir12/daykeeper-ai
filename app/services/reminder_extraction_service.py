"""Extract a reminder from natural language with clarification support."""

from datetime import datetime
from zoneinfo import ZoneInfo

from app.schemas import ReminderExtraction
from app.services.llm_service import LLMServiceError, get_llm


class ReminderExtractionService:
    @staticmethod
    def extract_reminder(user_text: str) -> ReminderExtraction:
        current_time = datetime.now(ZoneInfo("Asia/Karachi")).isoformat()
        prompt = f"""
You extract exactly one reminder for Daykeeper AI.
Current local date and time: {current_time}
User timezone: Asia/Karachi.

Return structured fields only.
Rules:
1. The title must be short and clear. Put any spoken detail into message.
2. due_at must be an ISO datetime with an explicit Asia/Karachi UTC+05:00 offset.
3. Never invent a date, time, or recurrence.
4. If the user gives a date but no exact time, set needs_clarification=true and ask for the time.
5. Phrases such as 'after 10 PM', 'around 10 PM', 'sometime after lunch', or 'later'
   are not exact times. Ask one concise question for the exact time.
6. A precise time such as 'at 10 PM' means 22:00.
7. If the date or AM/PM is unclear, ask for clarification.
8. If the date/time is missing, ask when the reminder should fire.
9. For repetition, use only one of these recurrence_rule values:
   FREQ=DAILY;INTERVAL=1, FREQ=WEEKLY;INTERVAL=1,
   FREQ=MONTHLY;INTERVAL=1. Use a larger INTERVAL only when requested.
10. If the user says weekdays or a recurrence pattern you cannot express with these rules,
    ask for clarification instead of inventing a schedule.
11. timezone must be Asia/Karachi unless the user explicitly names another timezone.

User request: {user_text}
"""
        try:
            structured_llm = get_llm().with_structured_output(
                ReminderExtraction,
                method="function_calling",
            )
            return structured_llm.invoke(prompt)
        except LLMServiceError:
            raise
        except Exception as error:
            raise LLMServiceError(
                "Could not understand the reminder request. Please try again."
            ) from error
