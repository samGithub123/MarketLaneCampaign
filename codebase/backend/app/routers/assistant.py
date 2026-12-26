"""The Marketing AI route: ask a question, get an answer with its evidence. It changes no business records."""
# The web framework's router and dependency
from fastapi import APIRouter, Depends
# Describes the request body
from pydantic import BaseModel, Field

# Who is asking
from app.core.security import current_user
# The assistant
from app.modules.assistant import service, simple_agent

router = APIRouter(prefix="/assistant", tags=["assistant"])


class Question(BaseModel):
    question: str = Field(min_length=1, max_length=service.MAX_QUESTION)


@router.post("/ask")
def ask(body: Question, user: dict = Depends(current_user)):
    # Every signed-in role may ask; what they are shown depends on the role
    return simple_agent.answer_question(body.question, user)
