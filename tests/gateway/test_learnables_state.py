from gateway.learnables_state import (
    classify_learnables_turn,
    clear_pending_draft,
    has_pending_draft,
)


LEARNABLES_PROMPT = "You are in Discord #learnables workflow mode."


def teardown_function():
    clear_pending_draft("session-1")
    clear_pending_draft("session-2")
    clear_pending_draft("session-3")
    clear_pending_draft("session-4")
    clear_pending_draft("session-5")


def test_review_turn_disables_save_toolsets_and_warns():
    state = classify_learnables_turn(
        session_key="session-1",
        channel_prompt=LEARNABLES_PROMPT,
        text="Her er emnet, vi vil arbejde med",
    )

    assert state.active is True
    assert state.mode == "review"
    assert state.disable_save_toolsets is True
    assert "Intet er gemt endnu" in state.prompt_note
    assert has_pending_draft("session-1") is False


def test_learn_trigger_creates_pending_draft_without_enabling_save():
    state = classify_learnables_turn(
        session_key="session-2",
        channel_prompt=LEARNABLES_PROMPT,
        text="lær det her",
    )

    assert state.active is True
    assert state.mode == "draft_pending"
    assert state.disable_save_toolsets is True
    assert "pending Learning Draft" in state.prompt_note
    assert has_pending_draft("session-2") is True


def test_confirmation_without_pending_must_not_unlock_save():
    state = classify_learnables_turn(
        session_key="session-3",
        channel_prompt=LEARNABLES_PROMPT,
        text="ja, gem",
    )

    assert state.active is True
    assert state.mode == "confirm_without_pending"
    assert state.disable_save_toolsets is True
    assert "ingen pending draft" in state.prompt_note.lower()
    assert has_pending_draft("session-3") is False


def test_confirmation_after_pending_unlocks_save_and_clears_state():
    classify_learnables_turn(
        session_key="session-4",
        channel_prompt=LEARNABLES_PROMPT,
        text="save this",
    )
    assert has_pending_draft("session-4") is True

    state = classify_learnables_turn(
        session_key="session-4",
        channel_prompt=LEARNABLES_PROMPT,
        text="ja, gem",
    )

    assert state.active is True
    assert state.mode == "confirm_pending"
    assert state.disable_save_toolsets is False
    assert "merge / replace / keep separate" in state.prompt_note
    assert has_pending_draft("session-4") is False


def test_non_learnables_channel_is_untouched():
    state = classify_learnables_turn(
        session_key="session-5",
        channel_prompt="Normal Discord channel prompt without learnables mode",
        text="lær det her",
    )

    assert state.active is False
    assert state.mode == "off"
    assert state.pending_draft is False
    assert state.disable_save_toolsets is False
    assert state.prompt_note == ""
    assert has_pending_draft("session-5") is False
