"""Lightweight deterministic intent routing for the orchestration foundation."""

import re


def classify_intent(text: str) -> str:
    """Classify common Daykeeper requests without an extra LLM round trip."""
    normalized = re.sub(r"\s+", " ", text.lower()).strip()

    reminder_terms = (
        "remind me", "set a reminder", "create a reminder", "my reminders",
        "reminder for", "notify me", "alert me", "schedule a reminder",
        "create reminder", "set reminder",
    )
    if any(term in normalized for term in reminder_terms):
        return "reminder"

    research_terms = (
        "research ", "research on", "research about", "investigate ",
        "write a research report", "prepare a research report",
        "compare sources about", "find academic sources",
    )
    if any(term in normalized for term in research_terms):
        return "research"

    memory_save_terms = (
        "remember that", "remember this", "save this as a memory",
        "save this in memory", "store this memory", "save to my memory",
    )
    memory_query_terms = (
        "what do you remember", "what have i told you", "show my memories",
        "my saved memories", "what is in my memory",
    )
    if any(term in normalized for term in memory_save_terms + memory_query_terms):
        return "memory"

    knowledge_terms = (
        "search my documents", "search my notes", "in my documents",
        "in my notes", "from my files", "according to my files",
        "knowledge base", "what did i save about", "find in my files",
        "look through my documents", "look in my notes",
    )
    if any(term in normalized for term in knowledge_terms):
        return "knowledge"

    task_terms = (
        "add a task", "create a task", "new task", "my tasks", "list my tasks",
        "show my tasks", "task for", "todo", "to-do",
    )
    if any(term in normalized for term in task_terms):
        return "productivity"

    return "chat"
