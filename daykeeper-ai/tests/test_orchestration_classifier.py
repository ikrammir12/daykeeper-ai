from app.orchestration.classifier import classify_intent


def test_reminder_request_routes_to_reminder():
    assert classify_intent("Remind me to study tomorrow at 2 PM") == "reminder"


def test_task_request_routes_to_productivity():
    assert classify_intent("Create a task to finish my Python assignment") == "productivity"


def test_explicit_memory_save_routes_to_memory():
    assert classify_intent("Remember that I prefer short explanations") == "memory"


def test_document_question_routes_to_knowledge():
    assert classify_intent("Search my documents for the RAG architecture") == "knowledge"


def test_general_question_routes_to_chat():
    assert classify_intent("Explain why the sky appears blue") == "chat"


def test_research_request_is_routed_to_research():
    assert classify_intent("Research the latest approaches to phishing detection") == "research"


def test_reminder_request_wins_when_it_mentions_research():
    assert classify_intent("Remind me to research phishing tomorrow") == "reminder"
