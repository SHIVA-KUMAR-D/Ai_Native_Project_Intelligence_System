from app.services.rag_service import (
    HIGH_IMPACT_PATTERN,
    roles_for_source,
    split_chunks,
)


def test_split_chunks_preserves_short_input_and_bounds_long_chunks() -> None:
    assert split_chunks("  short   context ") == ["short context"]

    content = "alpha " * 1000
    chunks = split_chunks(content)

    assert len(chunks) > 1
    assert all(0 < len(chunk) <= 1200 for chunk in chunks)
    assert all(chunks[index][-100:] in chunks[index + 1] for index in range(len(chunks) - 1))


def test_client_role_is_excluded_from_internal_sources() -> None:
    for source_type in ("risk", "decision", "task", "conversation"):
        assert "client" not in roles_for_source(source_type)
    assert "client" in roles_for_source("requirement")
    assert "client" in roles_for_source("module")


def test_high_impact_guardrail_detects_destructive_mutations() -> None:
    assert HIGH_IMPACT_PATTERN.search("delete the project")
    assert HIGH_IMPACT_PATTERN.search("merge this pull request")
    assert HIGH_IMPACT_PATTERN.search("change user permissions")
    assert not HIGH_IMPACT_PATTERN.search("summarize the project progress")
