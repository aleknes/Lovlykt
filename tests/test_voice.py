from fastapi.testclient import TestClient

from lovlykt.voice import voice_capability_manifest
from lovlykt.web import create_app


def test_voice_manifest_reserves_realtime_adapter():
    manifest = voice_capability_manifest()

    assert manifest.contract_version == "voice-poc-v1"
    assert manifest.current_transport == "form_post_to_existing_ask_pipeline"
    assert manifest.future_transport == "realtime_session_adapter"
    assert "browser_speech_recognition" in manifest.input_modes


def test_voice_capabilities_api():
    client = TestClient(create_app())

    response = client.get("/api/voice/capabilities")

    assert response.status_code == 200
    assert response.json()["future_transport"] == "realtime_session_adapter"


def test_voice_page_renders_poc_console():
    client = TestClient(create_app())

    response = client.get("/voice")

    assert response.status_code == 200
    assert "Tale-PoC" in response.text
    assert "data-voice-transcript" in response.text


def test_learning_page_renders_tracker():
    client = TestClient(create_app())

    response = client.get("/learning")

    assert response.status_code == 200
    assert "Læringsmål" in response.text
    assert "Basic LLM usage" in response.text
    assert "Realtime interactions" in response.text
