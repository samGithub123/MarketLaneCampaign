"""Try the assistant from the terminal. This calls OpenAI (a very small cost) and changes no records.

Run from codebase/backend:  .venv\\Scripts\\python -m app.modules.assistant.ask "Which sends are pending?"
"""
# Reads the question typed after the command
import sys

from app.core.security import Role
from app.modules.assistant import service


def main(words: list[str]) -> None:
    if not words:
        print(__doc__)
        return
    result = service.answer_question(" ".join(words), {"user_id": "analyst", "role": Role.ANALYST})
    found = result["evidence"]
    print(f"[{result['status']}{' ' + result['reason'] if result['reason'] else ''}] {result['answer']}")
    if found:
        print(f"  tool: {found['tool']} | mode: {found['mode']} | sources: {', '.join(found['sources'])}")
        print(f"  record summary: {found['summary']}")
    print(f"  worded by the model: {result['worded_by_model']} | trace: {result['trace_id']}")


if __name__ == "__main__":
    main(sys.argv[1:])
