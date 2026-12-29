from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from app.core.config import Settings


@pytest.mark.parametrize("configured, expected", [
    (None, "openai/gpt-oss-20b"),
    ("llama-3.1-8b-instant", "openai/gpt-oss-20b"),
    ("openai/gpt-oss-120b", "openai/gpt-oss-120b"),
])
def test_model_for_chat_and_stream(monkeypatch, configured, expected):
    monkeypatch.setenv("GROQ_API_KEY", "test-key")
    if configured is None:
        monkeypatch.delenv("GROQ_MODEL", raising=False)
    else:
        monkeypatch.setenv("GROQ_MODEL", configured)

    from app.services import llm

    monkeypatch.setattr(llm, "settings", Settings(_env_file=None))
    monkeypatch.setattr(llm, "Groq", Mock())
    service = llm.LLMService()
    create = service.client.chat.completions.create
    message = SimpleNamespace(content="OK")
    response = Mock(choices=[SimpleNamespace(message=message)])
    chunk = SimpleNamespace(choices=[SimpleNamespace(delta=message)])
    create.side_effect = [response, [chunk]]

    assert service.simple_query("Hello") == "OK"
    assert list(service.stream_simple_query("Hello")) == ["OK"]
    assert [call.kwargs["model"] for call in create.call_args_list] == [expected, expected]
