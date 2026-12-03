import json

from langchain_core.messages import AIMessage, ToolMessage

from app.workflow.nodes import extract_jobs


def tool_message(content: str, name: str = "search_jobs") -> ToolMessage:
    return ToolMessage(
        content=content,
        name=name,
        tool_call_id="call-1",
    )


def test_extracts_listings():
    payload = json.dumps(
        [
            {
                "title": "AI Engineer",
                "url": "https://example.com/job",
                "description": "Build things.",
            }
        ]
    )
    jobs = extract_jobs([tool_message(payload)])
    assert jobs == [
        {
            "title": "AI Engineer",
            "url": "https://example.com/job",
            "description": "Build things.",
        }
    ]


def test_filters_error_and_message_entries():
    payload = json.dumps(
        [
            {"error": "no key"},
            {"message": "no results"},
            {"title": "Valid role"},
        ]
    )
    assert extract_jobs([tool_message(payload)]) == [{"title": "Valid role"}]


def test_ignores_other_tool_messages():
    payload = json.dumps([{"title": "AI Engineer"}])
    assert extract_jobs([tool_message(payload, name="other_tool")]) == []


def test_invalid_json_returns_empty():
    assert extract_jobs([tool_message("not json")]) == []


def test_most_recent_search_tool_message_wins():
    older = tool_message(json.dumps([{"title": "Old"}]))
    newer = tool_message(json.dumps([{"title": "New"}]))
    messages = [older, AIMessage(content="between"), newer]
    assert extract_jobs(messages) == [{"title": "New"}]
