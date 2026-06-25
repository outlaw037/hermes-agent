"""Thread-scoped Learnables state and routing helpers.

This module keeps the Discord #learnables workflow on the safe path:
- no direct save on the first seed/review turn
- a pending draft stays pending until an explicit save confirmation
- save-related toolsets stay disabled until confirmation
"""
from __future__ import annotations

from dataclasses import dataclass
import re
import threading
import time
import unicodedata
from typing import Optional

LEARNABLES_CHANNEL_PROMPT_MARKER = "discord #learnables workflow mode"
LEARNABLES_DISABLED_TOOLSETS = ("memory", "skills")

_LEARN_TRIGGERS = (
    "learn this",
    "save this",
    "turn this into a workflow",
    "make this reusable",
    "lær det her",
    "gem det her",
    "gør det her genbrugeligt",
)

_SAVE_CONFIRM_TRIGGERS = (
    "ja, gem",
    "godkend",
    "confirm save",
    "save approved",
)

_REVIEW_NOTE = (
    "[LEARNABLES] Intet er gemt endnu. "
    "Du er i research-/review-rummet; svar med et Research Pack, hold det praktisk, "
    "og gem ikke noget endnu."
)

_DRAFT_NOTE = (
    "[LEARNABLES] Intet er gemt endnu. Der er nu et pending Learning Draft. "
    "Vis kun et renset Learning Draft og bed om eksplicit bekræftelse som 'ja, gem'."
)

_CONFIRM_WITH_PENDING_NOTE = (
    "[LEARNABLES] Pending draft er bekræftet. "
    "Hvis en lignende lært workflow allerede findes, så vis den og spørg om merge / replace / keep separate "
    "før du gemmer via den eksisterende learn/workflow-mekanisme."
)

_CONFIRM_WITHOUT_PENDING_NOTE = (
    "[LEARNABLES] Der findes ingen pending draft i denne tråd. Gem intet; "
    "bed om et emne-frø eller en frisk research-omgang."
)


@dataclass(frozen=True)
class LearnablesTurnState:
    """Decision object for a single Discord Learnables turn."""

    active: bool
    mode: str
    pending_draft: bool
    disable_save_toolsets: bool
    prompt_note: str = ""


@dataclass(frozen=True)
class _PendingDraft:
    trigger_text: str
    created_at: float


_pending_by_session: dict[str, _PendingDraft] = {}
_pending_lock = threading.Lock()


def _normalize_text(text: Optional[str]) -> str:
    raw = text or ""
    normalized = unicodedata.normalize("NFKD", raw)
    stripped = "".join(ch for ch in normalized if not unicodedata.combining(ch))
    return re.sub(r"\s+", " ", stripped).casefold().strip()


def is_learnables_channel_prompt(channel_prompt: Optional[str]) -> bool:
    """Return True when the ephemeral channel prompt marks a Learnables thread."""
    return LEARNABLES_CHANNEL_PROMPT_MARKER in _normalize_text(channel_prompt)


def has_pending_draft(session_key: str) -> bool:
    with _pending_lock:
        return session_key in _pending_by_session


def clear_pending_draft(session_key: str) -> None:
    with _pending_lock:
        _pending_by_session.pop(session_key, None)


def _set_pending_draft(session_key: str, trigger_text: str) -> None:
    with _pending_lock:
        _pending_by_session[session_key] = _PendingDraft(
            trigger_text=trigger_text.strip(),
            created_at=time.time(),
        )


def _matches_any_phrase(text: str, phrases: tuple[str, ...]) -> bool:
    return any(phrase in text for phrase in phrases)


def classify_learnables_turn(
    *,
    session_key: str,
    channel_prompt: Optional[str],
    text: Optional[str],
) -> LearnablesTurnState:
    """Classify a Learnables turn and update pending state safely.

    The hard guard is:
    - no save toolsets on the seed/review turn
    - no save toolsets while a pending draft exists
    - save toolsets only on the explicit confirmation turn with a pending draft
    """
    active = is_learnables_channel_prompt(channel_prompt)
    if not active:
        return LearnablesTurnState(
            active=False,
            mode="off",
            pending_draft=False,
            disable_save_toolsets=False,
            prompt_note="",
        )

    normalized = _normalize_text(text)
    pending = has_pending_draft(session_key)
    trigger = _matches_any_phrase(normalized, _LEARN_TRIGGERS)
    confirm = _matches_any_phrase(normalized, _SAVE_CONFIRM_TRIGGERS)

    if confirm and pending:
        clear_pending_draft(session_key)
        return LearnablesTurnState(
            active=True,
            mode="confirm_pending",
            pending_draft=False,
            disable_save_toolsets=False,
            prompt_note=_CONFIRM_WITH_PENDING_NOTE,
        )

    if trigger:
        _set_pending_draft(session_key, text or "")
        return LearnablesTurnState(
            active=True,
            mode="draft_pending",
            pending_draft=True,
            disable_save_toolsets=True,
            prompt_note=_DRAFT_NOTE,
        )

    if pending:
        return LearnablesTurnState(
            active=True,
            mode="draft_pending",
            pending_draft=True,
            disable_save_toolsets=True,
            prompt_note=_DRAFT_NOTE,
        )

    if confirm and not pending:
        return LearnablesTurnState(
            active=True,
            mode="confirm_without_pending",
            pending_draft=False,
            disable_save_toolsets=True,
            prompt_note=_CONFIRM_WITHOUT_PENDING_NOTE,
        )

    return LearnablesTurnState(
        active=True,
        mode="review",
        pending_draft=False,
        disable_save_toolsets=True,
        prompt_note=_REVIEW_NOTE,
    )
