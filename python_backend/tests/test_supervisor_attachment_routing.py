from app.agents.supervisor.nodes import route_request


def test_explicit_attached_file_inspection_routes_to_data_analyst():
    result = route_request({
        "query": "check the file attached in this conversation for this",
    })
    assert result["route"] == "data_analyst"
    assert result["execution_trace"][0]["reason"] == (
        "explicit_conversation_attachment_inspection"
    )


def test_short_follow_up_preserves_prior_attachment_inspection_intent():
    result = route_request({
        "query": "can you try again now",
        "recent_conversation_context": "check the file attached in this conversation for this",
    })
    assert result["route"] == "data_analyst"
    assert result["execution_trace"][0]["reason"] == "attachment_inspection_follow_up"
