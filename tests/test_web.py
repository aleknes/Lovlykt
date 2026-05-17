import json

from lovlykt.config import Settings
from lovlykt.learning import learning_tracker
from lovlykt.llm import ChatMessage
from lovlykt.web import (
    _available_answer_models,
    _parse_chat_history,
    _resolve_answer_model,
    _retrieval_query,
)


def test_parse_chat_history_keeps_valid_recent_messages():
    raw_history = json.dumps(
        [
            {"role": "system", "content": "ignored"},
            {"role": "user", "content": "Kan jeg bli sagt opp?"},
            {"role": "assistant", "content": "Hvilke fakta mangler?"},
            {"role": "user", "content": "Jeg er sykmeldt."},
        ]
    )

    messages = _parse_chat_history(raw_history)

    assert messages == [
        ChatMessage(role="user", content="Kan jeg bli sagt opp?"),
        ChatMessage(role="assistant", content="Hvilke fakta mangler?"),
        ChatMessage(role="user", content="Jeg er sykmeldt."),
    ]


def test_retrieval_query_includes_recent_user_context():
    history = [
        ChatMessage(role="user", content="Kan jeg bli sagt opp?"),
        ChatMessage(role="assistant", content="Det kommer an på flere fakta."),
        ChatMessage(role="user", content="Jeg er sykmeldt."),
    ]

    query = _retrieval_query(history, "Hva hvis jeg er i prøvetid?")

    assert query == "Kan jeg bli sagt opp?\nJeg er sykmeldt.\nHva hvis jeg er i prøvetid?"


def test_available_answer_models_include_configured_custom_default():
    settings = Settings(openai_answer_model="custom-answer-model")

    models = _available_answer_models(settings)

    assert models[0] == "custom-answer-model"
    assert "gpt-5.5" in models


def test_resolve_answer_model_rejects_unknown_request():
    settings = Settings(openai_answer_model="gpt-5.4-mini")

    model = _resolve_answer_model(settings, "not-a-listed-model")

    assert model == "gpt-5.4-mini"


def test_learning_tracker_covers_core_llm_rag_topics():
    tracker = learning_tracker()
    topics = {item.topic: item.status for item in tracker.items}

    assert topics["Basic LLM usage"] == "Check"
    assert topics["Embeddings"] == "Check"
    assert topics["Tool calling"] == "Partial"
    assert topics["Realtime interactions"] == "Partial"
    assert topics["MCP interface"] == "Planned"
