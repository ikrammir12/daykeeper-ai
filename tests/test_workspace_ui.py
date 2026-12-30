"""Backend behaviour added for the redesigned workspace."""

import pytest

from app.research import sources
from app.research.planner import ResearchPlan, ResearchSubQuestion
from app.services.preferences_service import DEFAULTS, PreferencesUpdate
from app.services.notification_service import NotificationDeliveryError, NotificationService


def test_research_reports_web_then_academic_stage(monkeypatch):
    monkeypatch.setattr(sources, "_web_search", lambda query, limit: [])
    monkeypatch.setattr(sources, "_academic_search", lambda query, limit: [])
    plan = ResearchPlan(title="Topic", scope="A scope long enough", subquestions=[
        ResearchSubQuestion(question="First research question?", purpose="Purpose of the first"),
        ResearchSubQuestion(question="Second research question?", purpose="Purpose of the second"),
    ])
    seen: list[str] = []
    sources.collect_research_sources(plan, include_web=True, include_academic=True, max_sources=4, on_stage=seen.append)
    assert seen == ["web", "academic"]


def test_email_channel_requires_configuration(monkeypatch):
    monkeypatch.delenv("SMTP_HOST", raising=False)
    with pytest.raises(NotificationDeliveryError):
        NotificationService.deliver("Title", "Message", "email", "you@example.com")


def test_preferences_reject_unknown_fields():
    with pytest.raises(ValueError):
        PreferencesUpdate(is_admin=True)
    assert DEFAULTS["personalize"] is False
