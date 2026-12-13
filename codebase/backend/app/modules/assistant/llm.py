"""All OpenAI calls go through ask(), so every call (successful or not) is logged."""
import time

from openai import OpenAI
from sqlalchemy import text

from app.core.config import settings
from app.core.trace import new_trace_id
from app.db.session import engine

LOG_SQL = text("""
    INSERT INTO audit.model_usage
        (purpose, provider, model, input_tokens, output_tokens, cached_tokens,
         latency_ms, status, trace_id)
    VALUES
        (:purpose, 'openai', :model, :input_tokens, :output_tokens, :cached_tokens,
         :latency_ms, :status, :trace_id)
""")


def ask(purpose: str, prompt: str, trace_id: str | None = None, max_tokens: int = 200) -> str:
    """Send one prompt and log tokens and latency. Cost stays empty until a dated price is applied."""
    if not settings.openai_api_key:
        raise RuntimeError("OPENAI_API_KEY is not set in codebase/.env")

    row = {"purpose": purpose, "model": settings.openai_model, "input_tokens": None,
           "output_tokens": None, "cached_tokens": None, "status": "OK",
           "trace_id": trace_id or new_trace_id()}
    started = time.perf_counter()
    try:
        client = OpenAI(api_key=settings.openai_api_key, timeout=30, max_retries=1)
        response = client.chat.completions.create(
            model=settings.openai_model,
            messages=[{"role": "user", "content": prompt}],
            max_tokens=max_tokens,
        )
        usage = response.usage
        details = usage.prompt_tokens_details
        row.update(model=response.model, input_tokens=usage.prompt_tokens,
                   output_tokens=usage.completion_tokens,
                   cached_tokens=details.cached_tokens if details else None)
        return response.choices[0].message.content
    except Exception as error:
        row["status"] = type(error).__name__  # the error type only, never the key or the prompt
        raise
    finally:
        row["latency_ms"] = int((time.perf_counter() - started) * 1000)
        with engine.begin() as conn:
            conn.execute(LOG_SQL, row)
