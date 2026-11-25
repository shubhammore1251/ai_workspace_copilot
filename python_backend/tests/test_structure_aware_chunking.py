from app.services.document_ingestion import (
    _expand_structured_sections,
    build_documents_from_sections,
    split_text,
)


def test_structure_aware_sections_keep_article_headings_and_page_metadata():
    sections = _expand_structured_sections(
        [
            {
                "text": (
                    'Article: "Error code SYNC-409 when connecting Slack"\\n'
                    "KB ID: ND-1077\\n"
                    "Symptom: The workspace is already linked.\\n\\n"
                    "Cause: Another Nimbusdesk account owns the connection.\\n\\n"
                    "Fix:\\n"
                    "- Ask a workspace admin to inspect other accounts.\\n"
                    "- Escalate to Billing Escalations if the owner is unavailable."
                ),
                "source": "page 1",
                "page": 1,
            }
        ]
    )

    assert len(sections) >= 3
    assert any("SYNC-409" in section.get("section_title", "") for section in sections)
    assert any("Cause:" in section["text"] for section in sections)
    assert all(section.get("page") == 1 for section in sections)


def test_split_text_respects_paragraph_boundaries_and_bounds_chunk_size():
    text = "\\n\\n".join(
        f"Section paragraph {index}. " + ("support troubleshooting details " * 35)
        for index in range(12)
    )

    chunks = split_text(text)

    assert len(chunks) > 1
    assert all(chunk.strip() for chunk in chunks)
    assert all(len(chunk) <= 2920 for chunk in chunks)
    assert any("Section paragraph 0" in chunk for chunk in chunks)
    assert any("Section paragraph 11" in chunk for chunk in chunks)


def test_document_metadata_contains_structure_strategy():
    from types import SimpleNamespace
    import uuid

    file_record = SimpleNamespace(
        id=uuid.uuid4(),
        user_id=uuid.uuid4(),
        ticket_conversation_id=None,
        conversation_id=None,
        file_role="workspace_document",
        original_filename="knowledge.pdf",
    )
    documents = build_documents_from_sections(
        file_record,
        [
            {
                "text": "Article: Billing\\n\\nCause: Seat count uses a snapshot.",
                "source": "page 2",
                "page": 2,
            }
        ],
    )

    assert documents
    metadata = documents[0].metadata
    assert metadata["chunk_strategy"] == "structure_aware_v2"
    assert metadata["page"] == 2
    assert metadata["section_title"] == "Article: Billing"
