"""One small real call to prove the key works and the call is logged.

Run from codebase/backend:  .venv\\Scripts\\python -m app.modules.assistant.verify_openai
"""
from app.core.trace import new_trace_id
from app.modules.assistant.llm import ask

trace_id = new_trace_id()
reply = ask("verify_setup", "Reply with exactly: MarketLane ready", trace_id=trace_id, max_tokens=10)
print("reply:", reply)
print("trace_id:", trace_id)
