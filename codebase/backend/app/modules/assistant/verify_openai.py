"""One small real call to prove the key works and the call is logged.

Run from codebase/backend:  .venv\\Scripts\\python -m app.modules.assistant.verify_openai
"""
# Makes a trace ID
from app.core.trace import new_trace_id
# The logged OpenAI call
from app.modules.assistant.llm import ask

# ID for this check
trace_id = new_trace_id()
# Send a tiny prompt, allowing at most 10 tokens in reply
reply = ask("verify_setup", "Reply with exactly: MarketLane ready", trace_id=trace_id, max_tokens=10)
# Show the reply
print("reply:", reply)
# Show the ID, to find the matching row in audit.model_usage
print("trace_id:", trace_id)
