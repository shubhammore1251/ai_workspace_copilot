import pytest


def test_action_registry_separates_read_and_write_capabilities():
    from app.tools.registry import classify_action_request

    read = classify_action_request("Search email for the invoice")
    assert read["allowlisted"] is True
    assert read["access"] == "read"
    assert read["requires_approval"] is False
    assert read["executor_enabled"] is False

    write = classify_action_request("Send email to the client")
    assert write["allowlisted"] is True
    assert write["access"] == "write"
    assert write["requires_approval"] is True
    assert write["executor_enabled"] is False


def test_unrecognized_action_is_not_silently_allowlisted():
    from app.tools.registry import classify_action_request

    result = classify_action_request("Delete every file in my account")
    assert result["allowlisted"] is False
    assert result["executor_enabled"] is False
    assert result["requires_approval"] is True


def test_text_table_parser_accepts_pipe_table_and_rejects_prose():
    pytest.importorskip("pandas")
    from app.agents.data_analyst.agent import _text_to_dataframe

    frame = _text_to_dataframe(
        "| Product | Sales |\n| --- | ---: |\n| A | 10 |\n| B | 20 |"
    )
    assert list(frame.columns) == ["Product", "Sales"]
    assert frame.to_dict(orient="records") == [
        {"Product": "A", "Sales": "10"},
        {"Product": "B", "Sales": "20"},
    ]

    with pytest.raises(ValueError, match="No reliably delimited table"):
        _text_to_dataframe("This is prose, not a table.")


def test_url_reader_rejects_localhost_without_network_access():
    from tools.web_scraper import _validate_public_url

    with pytest.raises(ValueError, match="Private and local network"):
        _validate_public_url("http://localhost/admin")
