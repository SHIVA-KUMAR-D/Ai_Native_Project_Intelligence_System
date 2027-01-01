from app.services.generation import normalize_markdown_newlines


def test_normalize_markdown_newlines_decodes_escaped_and_preserves_real_lines() -> None:
    assert normalize_markdown_newlines(r"# Report\n\n## Summary") == "# Report\n\n## Summary"
    assert normalize_markdown_newlines("# Report\n\n## Summary") == "# Report\n\n## Summary"
