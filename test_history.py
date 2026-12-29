import asyncio
import json
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from unittest.mock import Mock

import pytest

from app.memory.cache import ResearchCache
from app.memory.conversation import ConversationMemory
from app.memory.store import JSONStore


@pytest.fixture
def memory(tmp_path, monkeypatch):
    monkeypatch.setattr(JSONStore, "BASE_DIR", tmp_path)
    return ConversationMemory()


def test_reload_and_concurrent_appends(memory):
    sid = memory.create_session()
    created = memory.get_summary(sid)["created_at"]
    assert datetime.fromisoformat(created).utcoffset() == timedelta(0)
    memory.add_message(sid, "user", "First question")
    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(lambda i: memory.add_message(sid, "assistant", str(i)), range(32)))
    reopened = ConversationMemory()
    assert len(reopened.get_history(sid)) == 33
    [summary] = reopened.list_sessions()
    assert summary["created_at"] == created
    assert summary["message_count"] == 33
    assert summary["topic"] == "First question"
    assert summary["last_activity"] == reopened.get_history(sid)[-1]["timestamp"]


def test_write_failure_preserves_previous_history(memory, monkeypatch):
    sid = memory.create_session()
    memory.add_message(sid, "user", "Please save")
    monkeypatch.setattr("app.memory.store.os.replace", Mock(side_effect=OSError("disk full")))
    with pytest.raises(OSError):
        memory.add_message(sid, "assistant", "Should fail")
    assert memory.get_summary(sid)["message_count"] == 1


@pytest.fixture
def pipeline(memory, monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "test")
    from app.services.pipeline import AgentPipeline

    agent = AgentPipeline()
    agent.memory = memory
    agent.cache = ResearchCache()
    agent.planner = agent.researcher = agent.critic = Mock()
    agent.planner.run.return_value = {"success": True, "output": {}}
    agent.llm = Mock()
    return agent


def test_stats_include_all_nonempty_sessions_and_active_cache(pipeline):
    store = pipeline.memory.store
    store._write({str(i): {"session_id": str(i), "messages": [{"role": "user", "content": "Hi"}]}
                  for i in range(1005)})
    pipeline.memory.create_session()
    pipeline.cache.set("expired", {}, ttl_hours=-1)
    pipeline.cache.set("fresh", {})
    pipeline.cache.increment_hits("fresh")
    assert pipeline.get_pipeline_stats() == {
        "total_sessions": 1005, "total_messages": 1005, "cache_entries": 1, "cache_hits": 1
    }


def test_stream_and_failed_followup(pipeline):
    async def run(sid=None):
        return [json.loads(line[6:]) async for line in pipeline.stream_run("Test query", session_id=sid)]

    pipeline.llm.stream_chat.return_value = ["## Result", "\n\n**Text**"]
    events = asyncio.run(run())
    assert events[-1]["type"] == "done"
    sid = events[0]["session_id"]
    assert pipeline.memory.get_history(sid)[1]["content"] == "## Result\n\n**Text**"
    pipeline.llm.stream_chat.side_effect = RuntimeError("unavailable")
    assert asyncio.run(run(sid))[-1]["type"] == "error"
    assert [msg["role"] for msg in pipeline.memory.get_history(sid)] == ["user", "assistant", "user"]
