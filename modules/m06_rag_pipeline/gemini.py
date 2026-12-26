"""The only module that sends a request to Google's Gemini API."""
import os
from pathlib import Path

from dotenv import dotenv_values
from google import genai
from google.genai import types

from .evidence import INSTRUCTIONS, Reply

DEFAULT_MODEL = "gemini-3.1-flash-lite"
ENV_FILE = Path(__file__).resolve().parents[2] / ".env"


class GeminiKeyError(ValueError):
    """A key configuration error safe to display in the terminal."""


def load_api_key():
    key = os.getenv("GEMINI_API_KEY", "").strip()
    if key:
        print("Loaded GEMINI_API_KEY from the environment.")
        return key

    # Read only on demand, without exporting .env settings to other modules.
    try:
        values = dotenv_values(ENV_FILE, encoding="utf-8-sig", interpolate=False)
    except (OSError, UnicodeError):
        raise GeminiKeyError(
            "Could not read the project-root .env. Check permissions and save it as UTF-8."
        ) from None

    key = (values.get("GEMINI_API_KEY") or "").strip()
    if not key:
        raise GeminiKeyError(
            "GEMINI_API_KEY is missing or empty. In the project-root .env, paste your "
            "key after GEMINI_API_KEY= and save. Run without --live for local preview."
        )
    print("Loaded GEMINI_API_KEY from the project-root .env.")
    return key


def open_client():
    return genai.Client(
        api_key=load_api_key(), vertexai=False,
        http_options=types.HttpOptions(
            timeout=60_000, retry_options=types.HttpRetryOptions(attempts=1)
        ),
    )


def generate(client, prompt, model_name=DEFAULT_MODEL):
    response = client.models.generate_content(
        model=model_name,
        contents=prompt,
        config=types.GenerateContentConfig(
            system_instruction=INSTRUCTIONS,
            response_mime_type="application/json",
            response_json_schema=Reply.model_json_schema(),
        ),
    )
    # Do not display partial replies when a response is blocked or truncated.
    if not response.candidates or response.candidates[0].finish_reason != types.FinishReason.STOP:
        return ""
    return response.text or ""
