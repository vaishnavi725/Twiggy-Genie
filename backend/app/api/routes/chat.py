"""Genie chat, conversation history, and real SSE streaming routes."""

import json
import queue
import threading
from collections.abc import Generator

from fastapi import APIRouter, Depends, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.agents.conversation_manager import ConversationManager
from app.agents.genie_agent import GenieAgent
from app.api.deps import get_clock, get_current_user
from app.core.clock import Clock
from app.db.session import get_db
from app.models.user import User

router = APIRouter(prefix="/api/chat", tags=["chat"])


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    conversation_id: str | None = None
    language: str | None = Field(default=None, max_length=10)


class ConversationOut(BaseModel):
    id: str
    title: str
    created_at: str
    updated_at: str


@router.get("/conversations", response_model=list[ConversationOut])
def list_conversations(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[ConversationOut]:
    convs = ConversationManager(db).list_conversations(current_user.id)
    return [
        ConversationOut(
            id=c.id,
            title=c.title,
            created_at=c.created_at.isoformat(),
            updated_at=c.updated_at.isoformat(),
        )
        for c in convs
    ]


@router.post("/conversations", response_model=ConversationOut, status_code=status.HTTP_201_CREATED)
def create_conversation(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ConversationOut:
    c = ConversationManager(db).create_conversation(current_user.id)
    return ConversationOut(
        id=c.id,
        title=c.title,
        created_at=c.created_at.isoformat(),
        updated_at=c.updated_at.isoformat(),
    )


@router.get("/conversations/{conversation_id}/messages")
def get_conversation_messages(
    conversation_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict]:
    msgs = ConversationManager(db).get_messages(current_user.id, conversation_id)
    return [
        {
            "id": m.id,
            "role": m.role,
            "content": m.content,
            "tool_trace": m.tool_trace,
            "metadata": m.meta,
            "created_at": m.created_at.isoformat(),
        }
        for m in msgs
    ]


@router.post("")
def chat_turn(
    payload: ChatRequest,
    current_user: User = Depends(get_current_user),
    clock: Clock = Depends(get_clock),
    db: Session = Depends(get_db),
) -> dict:
    """Synchronous Genie agent turn returning reply, real tool_trace, preview, and live cart."""
    result = GenieAgent(db, clock=clock).run_turn(
        user_id=current_user.id,
        message=payload.message,
        conversation_id=payload.conversation_id,
        language=payload.language,
    )
    return {
        "conversation_id": result.conversation_id,
        "language": result.language,
        "reply": result.reply,
        "action_taken": result.action_taken,
        "constraints": result.constraints,
        "agent_steps": result.agent_steps,
        "tool_trace": result.tool_trace,
        "events": result.events,
        "recommendations": result.recommendations,
        "preview": result.preview,
        "order": result.order,
        "cart": result.cart,
        "asked_clarifying_question": result.asked_clarifying_question,
        "asked_high_value_confirm": result.asked_high_value_confirm,
        "refused_or_offered_alternative": result.refused_or_offered_alternative,
        "latency_ms": result.latency_ms,
        "llm_info": result.llm_info,
        "estimated_cost_usd": result.estimated_cost_usd,
    }


@router.post("/stream")
def chat_stream(
    payload: ChatRequest,
    current_user: User = Depends(get_current_user),
    clock: Clock = Depends(get_clock),
    db: Session = Depends(get_db),
) -> StreamingResponse:
    """Stream real execution events incrementally over Server-Sent Events (SSE)."""
    bind = db.get_bind()
    user_id = current_user.id
    # Release any read transaction snapshot on the request session before spawning worker thread
    db.rollback()

    def event_gen() -> Generator[str, None, None]:
        # Emit immediate progress frame so TTFB / first SSE stays well under 1s
        yield (
            "event: thinking\n"
            f"data: {json.dumps({'stage': 'thinking', 'detail': 'Understanding your request...', 'data': {}})}\n\n"
        )

        q: queue.Queue[tuple[str, dict] | tuple[str, None]] = queue.Queue()

        def on_event(stage: str, ev: dict) -> None:
            q.put((stage, ev))

        def worker() -> None:
            worker_db = Session(bind=bind, autoflush=False, autocommit=False, expire_on_commit=False)
            try:
                result = GenieAgent(worker_db, clock=clock).run_turn(
                    user_id=user_id,
                    message=payload.message,
                    conversation_id=payload.conversation_id,
                    emitter=on_event,
                    language=payload.language,
                )
                final_payload = {
                    "conversation_id": result.conversation_id,
                    "language": result.language,
                    "reply": result.reply,
                    "action_taken": result.action_taken,
                    "constraints": result.constraints,
                    "agent_steps": result.agent_steps,
                    "tool_trace": result.tool_trace,
                    "recommendations": result.recommendations,
                    "preview": result.preview,
                    "order": result.order,
                    "cart": result.cart,
                    "latency_ms": result.latency_ms,
                    "llm_info": result.llm_info,
                }
                q.put(("done", final_payload))
            except Exception as exc:
                q.put(("error", {"stage": "error", "detail": str(exc), "data": {}}))
            finally:
                worker_db.close()
                q.put(("__end__", None))

        thread = threading.Thread(target=worker, daemon=True)
        thread.start()

        while True:
            stage, data = q.get()
            if stage == "__end__":
                break
            yield f"event: {stage}\ndata: {json.dumps(data)}\n\n"
        thread.join(timeout=1.0)

    return StreamingResponse(
        event_gen(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
