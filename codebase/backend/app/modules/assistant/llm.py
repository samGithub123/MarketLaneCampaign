"""All OpenAI calls go through ask(), so every call (successful or not) is logged."""
# Used to time the call
import time

# The official OpenAI library
from openai import OpenAI
# text() marks a string as SQL
from sqlalchemy import text

# API key and model name
from app.core.config import settings
# Makes an ID when the caller gives none
from app.core.trace import new_trace_id
# The database connection
from app.db.session import engine

# SQL that adds one log row; names starting with ":" are filled in from a dictionary
LOG_SQL = text("""
    INSERT INTO audit.model_usage
        (purpose, provider, model, input_tokens, output_tokens, cached_tokens,
         latency_ms, status, trace_id)
    VALUES
        (:purpose, 'openai', :model, :input_tokens, :output_tokens, :cached_tokens,
         :latency_ms, :status, :trace_id)
""")


# Send a prompt to OpenAI and return the reply text
def ask(purpose: str, prompt: str, trace_id: str | None = None, max_tokens: int = 200, system: str | None = None) -> str:
    """Send one prompt and log tokens and latency. Cost stays empty until a dated price is applied."""
    # No key configured
    if not settings.openai_api_key:
        # Stop before calling OpenAI
        raise RuntimeError("OPENAI_API_KEY is not set in codebase/.env")

    # Start the log row; unknown numbers stay empty
    row = {"purpose": purpose, "model": settings.openai_model, "input_tokens": None,
           # Status is OK unless an error changes it
           "output_tokens": None, "cached_tokens": None, "status": "OK",
           # Use the caller's trace ID, or make a new one
           "trace_id": trace_id or new_trace_id()}
    # Note the start time
    started = time.perf_counter()
    # Try the call
    try:
        # Create the client: give up after 30 seconds, retry once
        client = OpenAI(api_key=settings.openai_api_key, timeout=30, max_retries=1)
        # Ask the model for a reply
        response = client.chat.completions.create(
            # Which model to use
            model=settings.openai_model,
            # Fixed rules go in the system message; the question or data goes in the user message
            messages=([{"role": "system", "content": system}] if system else []) + [{"role": "user", "content": prompt}],
            # 0 = as repeatable as the model allows
            temperature=0,
            # Longest reply allowed, in tokens
            max_tokens=max_tokens,
        )
        # Token counts reported by OpenAI
        usage = response.usage
        # Extra detail, such as cached tokens (may be missing)
        details = usage.prompt_tokens_details
        # Record the exact model version and the token counts
        row.update(model=response.model, input_tokens=usage.prompt_tokens,
                   # Tokens in the reply
                   output_tokens=usage.completion_tokens,
                   # Cached input tokens, if reported
                   cached_tokens=details.cached_tokens if details else None)
        # Return the reply text (the finally block still runs first)
        return response.choices[0].message.content
    # Anything went wrong
    except Exception as error:
        # Log the kind of error
        row["status"] = type(error).__name__  # the error type only, never the key or the prompt
        # Pass the error on to the caller
        raise
    # This runs after success and after failure
    finally:
        # Time taken in milliseconds
        row["latency_ms"] = int((time.perf_counter() - started) * 1000)
        # Open a transaction that saves itself on success
        with engine.begin() as conn:
            # Write the log row
            conn.execute(LOG_SQL, row)
