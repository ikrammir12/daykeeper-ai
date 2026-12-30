# Current date and timezone
from datetime import datetime
from zoneinfo import ZoneInfo

# Logging and error handling
import logging

# Existing Groq connection
from app.services.llm_service import get_llm, LLMServiceError

# Structured extraction schema
from app.schemas import TaskExtraction


logger = logging.getLogger(__name__)

# Initial project timezone from the blueprint
APP_TIMEZONE = ZoneInfo("Asia/Karachi")


class TaskExtractionService:

    @staticmethod
    def extract_task(user_text: str) -> TaskExtraction:

        # Get current date and time in project timezone
        current_time = datetime.now(APP_TIMEZONE).isoformat()

        # Instructions for the LLM
        prompt = f"""
You are a task extraction assistant for Daykeeper AI.

Current local date and time: {current_time}
Timezone: Asia/Karachi (UTC+05:00)

Extract ONE task from the user's request.

Rules:
1. Extract a short, clear task title.
2. Extract a description only when useful.
3. Extract priority as low, medium, or high.
4. Extract a category only when reasonably clear.
5. Convert relative dates using the supplied current date and time.
6. All due_at values must include the Asia/Karachi timezone offset.
7. Do not invent a deadline if the user did not provide one.
8. If the user provides a deadline but its date or time is ambiguous,
   set needs_clarification to true and provide a short question.
9. If a date is provided without a time, ask what time to use,
   because this application currently stores deadlines as datetimes.
10. If AM or PM is unclear, ask for clarification.
11. If the request does not clearly describe one task,
    ask for clarification instead of inventing task details.
12. Default priority is medium when the user does not specify it.

User request:
{user_text}
"""

        try:
            # Convert the Groq model into a structured-output model
            structured_llm = get_llm().with_structured_output(
                TaskExtraction,
                method="function_calling"
            )

            # Ask Groq to extract the task fields
            result = structured_llm.invoke(prompt)

            # Return validated Pydantic object
            return result

        except LLMServiceError:
            raise

        except Exception as error:
            logger.exception("Task extraction failed")

            raise LLMServiceError(
                "Could not extract task information from the request."
            ) from error