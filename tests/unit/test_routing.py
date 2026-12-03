from app.workflow.routing import is_job_query, route_after_retrieve


def make_state(**overrides):
    state = {
        "question": "What is my experience?",
        "source": None,
        "context": [],
        "answer": "",
        "messages": [],
        "search_results": "",
        "jobs": [],
        "use_web_search": None,
    }
    state.update(overrides)
    return state


def test_job_keywords():
    assert is_job_query("Find Python jobs")
    assert is_job_query("Any remote roles?")
    assert not is_job_query("Summarise my resume")


def test_override_true_forces_search():
    assert route_after_retrieve(make_state(use_web_search=True)) == "web_search_node"


def test_override_false_forces_generate():
    assert (
        route_after_retrieve(make_state(question="Find jobs", use_web_search=False))
        == "generate"
    )


def test_job_keyword_routes_to_search():
    assert (
        route_after_retrieve(make_state(question="Find jobs", context=["x"]))
        == "web_search_node"
    )


def test_missing_context_routes_to_search():
    assert route_after_retrieve(make_state(context=[])) == "web_search_node"


def test_context_routes_to_generate():
    assert route_after_retrieve(make_state(context=["x"])) == "generate"
