"""Bounded in-memory conversation state for the Twiggy Genie agent."""

from __future__ import annotations

from collections import OrderedDict
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

MAX_MESSAGES_PER_CONVERSATION = 20
MAX_CONVERSATIONS = 200
MAX_TRACKED_ITEMS = 15


@dataclass
class ConversationMessage:
    role: str  # "user" | "assistant"
    content: str
    at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def to_dict(self) -> dict[str, str]:
        return {"role": self.role, "content": self.content, "at": self.at}


@dataclass
class ConversationState:
    conversation_id: str
    user_id: int
    messages: list[ConversationMessage] = field(default_factory=list)
    # Hard safety/dietary constraints are strictly separate from soft preferences.
    hard_dietary_restrictions: dict[str, Any] = field(default_factory=dict)
    preferences: dict[str, Any] = field(default_factory=dict)
    last_restaurants: list[dict[str, Any]] = field(default_factory=list)
    last_dishes: list[dict[str, Any]] = field(default_factory=list)
    active_cart_id: int | None = None
    pending_checkout: dict[str, Any] | None = None
    # Server-controlled confirmation approvals bound to confirmation_id + cart_fingerprint.
    approved_confirmation_id: str | None = None
    approved_fingerprint: str | None = None
    high_value_approved_confirmation_id: str | None = None
    high_value_approved_fingerprint: str | None = None
    updated_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def clear_approvals(self) -> None:
        self.approved_confirmation_id = None
        self.approved_fingerprint = None
        self.high_value_approved_confirmation_id = None
        self.high_value_approved_fingerprint = None

    def invalidate_pending_checkout(self) -> None:
        self.pending_checkout = None
        self.clear_approvals()

    def add_message(self, role: str, content: str) -> None:
        self.messages.append(ConversationMessage(role=role, content=content))
        if len(self.messages) > MAX_MESSAGES_PER_CONVERSATION:
            self.messages = self.messages[-MAX_MESSAGES_PER_CONVERSATION:]
        self.updated_at = datetime.now(timezone.utc).isoformat()

    def set_last_dishes(self, dishes: list[dict[str, Any]]) -> None:
        self.last_dishes = [
            {
                "id": d.get("id"),
                "name": d.get("name"),
                "restaurant_id": d.get("restaurant_id"),
                "price": d.get("price"),
                "veg_type": d.get("veg_type"),
                "spice_level": d.get("spice_level"),
            }
            for d in dishes[:MAX_TRACKED_ITEMS]
            if d.get("id")
        ]

    def set_last_restaurants(self, restaurants: list[dict[str, Any]]) -> None:
        self.last_restaurants = [
            {
                "id": r.get("id"),
                "name": r.get("name"),
                "city": r.get("city"),
                "cuisine": r.get("cuisine"),
                "price_band": r.get("price_band"),
            }
            for r in restaurants[:MAX_TRACKED_ITEMS]
            if r.get("id")
        ]

    def to_summary_dict(self) -> dict[str, Any]:
        return {
            "conversation_id": self.conversation_id,
            "user_id": self.user_id,
            "messages": [m.to_dict() for m in self.messages],
            "hard_dietary_restrictions": dict(self.hard_dietary_restrictions),
            "preferences": dict(self.preferences),
            "last_restaurants": list(self.last_restaurants),
            "last_dishes": list(self.last_dishes),
            "active_cart_id": self.active_cart_id,
            "pending_checkout": self.pending_checkout,
            "updated_at": self.updated_at,
        }


class ConversationStore:
    """LRU-bounded in-memory conversation store (lightweight for 8 GB RAM)."""

    def __init__(self, *, max_conversations: int = MAX_CONVERSATIONS):
        self._max_conversations = max_conversations
        self._items: OrderedDict[str, ConversationState] = OrderedDict()

    def get_or_create(
        self, conversation_id: str | None, *, user_id: int
    ) -> ConversationState:
        if conversation_id and conversation_id in self._items:
            state = self._items[conversation_id]
            if state.user_id != user_id:
                raise PermissionError("Conversation belongs to another user.")
            self._items.move_to_end(conversation_id)
            return state
        cid = conversation_id or str(uuid4())
        state = ConversationState(conversation_id=cid, user_id=user_id)
        self._items[cid] = state
        self._items.move_to_end(cid)
        while len(self._items) > self._max_conversations:
            self._items.popitem(last=False)
        return state

    def get(self, conversation_id: str, *, user_id: int | None = None) -> ConversationState | None:
        state = self._items.get(conversation_id)
        if state is None:
            return None
        if user_id is not None and state.user_id != user_id:
            raise PermissionError("Conversation belongs to another user.")
        return state

    def delete(self, conversation_id: str, *, user_id: int | None = None) -> bool:
        state = self._items.get(conversation_id)
        if state is None:
            return False
        if user_id is not None and state.user_id != user_id:
            raise PermissionError("Conversation belongs to another user.")
        del self._items[conversation_id]
        return True
