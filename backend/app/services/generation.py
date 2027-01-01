from typing import TypeVar

from google.genai import types
from google.genai.errors import APIError
from pydantic import BaseModel

from app.config import settings
from app.services.genai_client import client as genai_client


ResponseModel = TypeVar("ResponseModel", bound=BaseModel)


def normalize_markdown_newlines(content: str) -> str:
    return content.replace("\\r\\n", "\n").replace("\\n", "\n")


async def generate_structured(
    *,
    prompt: str,
    system_instruction: str,
    response_schema: type[ResponseModel],
) -> ResponseModel:
    try:
        response = await genai_client.aio.models.generate_content(
            model=settings.gemini_model,
            contents=prompt,
            config=types.GenerateContentConfig(
                system_instruction=system_instruction,
                response_mime_type="application/json",
                response_schema=response_schema,
                temperature=0.2,
            ),
        )
    except APIError as exc:
        raise RuntimeError(
            f"Generation provider error ({exc.code}): {exc.message}"
        ) from exc
    if isinstance(response.parsed, response_schema):
        return response.parsed
    if response.text:
        return response_schema.model_validate_json(response.text)
    raise RuntimeError("Gemini returned no structured output.")
