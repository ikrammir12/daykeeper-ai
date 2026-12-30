"""Manually test the Groq connection without microphone or speakers."""

from app.services.llm_service import generate_response, LLMServiceError


if __name__ == "__main__":
    try:
        answer = generate_response("Explain Python functions in two simple sentences.")
        print(answer)
    except LLMServiceError as error:
        print("LLM test failed:", error)
