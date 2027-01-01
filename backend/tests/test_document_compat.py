import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

from app.auth import CurrentUser
from app.main import list_project_documents


class QueryResult:
    def __init__(self, *, rows=(), first=None):
        self._rows = rows
        self._first = first

    def first(self):
        return self._first

    def mappings(self):
        return self

    def all(self):
        return self._rows


def test_list_documents_normalizes_legacy_generated_markdown_only() -> None:
    legacy_report = {
        "id": uuid4(),
        "doc_type": "report",
        "content": r"# Report\n\n## Summary",
    }
    legacy_presentation = {
        "id": uuid4(),
        "doc_type": "presentation",
        "content": r"# Slides\n\n## Overview",
    }
    sdlc_document = {
        "id": uuid4(),
        "doc_type": "sdlc",
        "content": r"Keep this literal sequence: \n",
    }
    session = SimpleNamespace(
        execute=AsyncMock(
            side_effect=[
                QueryResult(first=object()),
                QueryResult(rows=[legacy_report, legacy_presentation, sdlc_document]),
            ]
        )
    )
    user = CurrentUser(
        id=uuid4(),
        company_id=uuid4(),
        email="pm@example.com",
        role="pm",
        full_name="Project Manager",
    )

    async def list_documents():
        return await list_project_documents(uuid4(), session, user)

    documents = asyncio.run(list_documents())

    assert documents[0]["content"] == "# Report\n\n## Summary"
    assert documents[1]["content"] == "# Slides\n\n## Overview"
    assert documents[2]["content"] == r"Keep this literal sequence: \n"
