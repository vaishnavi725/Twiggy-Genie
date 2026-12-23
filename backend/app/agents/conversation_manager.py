"""Conversation persistence manager keeping multi-turn history strictly per user."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import ForbiddenError, NotFoundError
from app.models.agent import Conversation, Message


class ConversationManager:
    def __init__(self, db: Session) -> None:
        self.db = db

    def list_conversations(self, user_id: str, limit: int = 30) -> list[Conversation]:
        return list(
            self.db.scalars(
                select(Conversation)
                .where(Conversation.user_id == user_id)
                .order_by(Conversation.updated_at.desc())
                .limit(limit)
            ).all()
        )

    def create_conversation(self, user_id: str, title: str = "New conversation") -> Conversation:
        conv = Conversation(user_id=user_id, title=title[:180])
        self.db.add(conv)
        self.db.commit()
        self.db.refresh(conv)
        return conv

    def get_conversation_for_user(self, user_id: str, conversation_id: str) -> Conversation:
        conv = self.db.get(Conversation, conversation_id)
        if not conv:
            raise NotFoundError("Conversation", conversation_id)
        if conv.user_id != user_id:
            raise ForbiddenError("You cannot access another user's conversation.")
        return conv

    def get_messages(self, user_id: str, conversation_id: str, limit: int = 50) -> list[Message]:
        self.get_conversation_for_user(user_id, conversation_id)
        return list(
            self.db.scalars(
                select(Message)
                .where(Message.conversation_id == conversation_id)
                .order_by(Message.created_at.asc(), Message.id.asc())
                .limit(limit)
            ).all()
        )

    def add_message(
        self,
        *,
        user_id: str,
        conversation_id: str,
        role: str,
        content: str,
        tool_trace: list[dict] | None = None,
        metadata: dict | None = None,
    ) -> Message:
        conv = self.get_conversation_for_user(user_id, conversation_id)
        if role == "user" and conv.title == "New conversation":
            conv.title = " ".join(content.strip().split())[:72] or "New conversation"
        msg = Message(
            conversation_id=conversation_id,
            role=role,
            content=content,
            tool_trace=tool_trace or [],
            meta=metadata or {},
        )
        self.db.add(msg)
        self.db.commit()
        self.db.refresh(msg)
        return msg
