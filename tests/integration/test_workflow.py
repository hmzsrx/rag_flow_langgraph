import pytest


async def test_document_question_skips_web_search(workflow_env):
    workflow_env.vector_store.retrieve_result = ["doc chunk"]

    result = await workflow_env.workflow.answer(
        "What skills do I have?",
        "thread-doc",
    )

    assert result.answer == "Final answer."
    assert result.context == ["doc chunk"]
    assert result.jobs == []
    assert workflow_env.agent.calls == 0


async def test_job_question_calls_search_agent(workflow_env):
    workflow_env.vector_store.retrieve_result = []

    result = await workflow_env.workflow.answer(
        "Find AI Engineer jobs in Dubai",
        "thread-jobs",
    )

    assert workflow_env.agent.calls == 1
    assert [job.title for job in result.jobs] == ["AI Engineer"]
    assert result.jobs[0].url == "https://example.com/job"


async def test_web_search_can_be_disabled(workflow_env):
    workflow_env.vector_store.retrieve_result = []

    await workflow_env.workflow.answer(
        "Find AI Engineer jobs",
        "thread-no-search",
        use_web_search=False,
    )

    assert workflow_env.agent.calls == 0


async def test_web_search_can_be_forced(workflow_env):
    workflow_env.vector_store.retrieve_result = ["doc chunk"]

    await workflow_env.workflow.answer(
        "What skills do I have?",
        "thread-forced-search",
        use_web_search=True,
    )

    assert workflow_env.agent.calls == 1


async def test_history_is_persisted_per_thread(workflow_env):
    workflow_env.vector_store.retrieve_result = ["doc chunk"]

    await workflow_env.workflow.answer("First question", "thread-history")
    await workflow_env.workflow.answer("Second question", "thread-history")

    messages = await workflow_env.workflow.messages("thread-history")

    assert [message["role"] for message in messages] == [
        "user",
        "assistant",
        "user",
        "assistant",
    ]
    assert messages[1]["context"] == ["doc chunk"]
    assert messages[0]["content"] == "First question"


async def test_empty_question_is_rejected(workflow_env):
    with pytest.raises(ValueError):
        await workflow_env.workflow.answer("   ", "thread-empty")
