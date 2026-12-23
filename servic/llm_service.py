from langchain_groq import ChatGroq
from dotenv import load_dotenv
import os
load_dotenv()
api_key = os.getenv("GROQ_API_KEY")

def get_LLM():
    if not api_key:
        raise RuntimeError("GROQ API KEY NOT CONGIQURE")


    llm = ChatGroq(
    api_key,
    model="openai/gpt-oss-20b",
    reasoning_effort="medium",
    temperature=1
    )

    return llm


