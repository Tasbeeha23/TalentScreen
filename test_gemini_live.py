"""Temporary live connectivity check for the configured Gemini API key."""

import re

from backend import config


def _sanitized_message(error: Exception) -> str:
    """Return an error summary without exposing credentials or URL parameters."""
    message = str(error)
    if config.GEMINI_API_KEY:
        message = message.replace(config.GEMINI_API_KEY, "[REDACTED]")
    message = re.sub(
        r"(?i)(api[_-]?key|key|authorization)(\s*[=:]\s*)[^\s,;]+",
        r"\1\2[REDACTED]",
        message,
    )
    message = re.sub(r"https?://\S+", "[URL REDACTED]", message)
    return message or "No error message provided."


def main() -> None:
    try:
        from google import genai

        client = genai.Client(api_key=config.GEMINI_API_KEY)
        response = client.interactions.create(
            model=config.GEMINI_MODEL,
            input="Reply with exactly: Gemini connection successful.",
        )
        print(response.output_text)
    except Exception as error:
        status_code = getattr(error, "code", None)
        if not isinstance(status_code, int):
            status_code = getattr(error, "status_code", None)
        if not isinstance(status_code, int):
            response_obj = getattr(error, "response", None)
            status_code = getattr(response_obj, "status_code", None)
        print(f"Exception: {type(error).__name__}")
        if isinstance(status_code, int):
            print(f"HTTP status: {status_code}")
        print(f"Error: {_sanitized_message(error)}")


if __name__ == "__main__":
    main()
