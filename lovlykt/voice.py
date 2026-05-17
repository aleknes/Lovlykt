from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class VoiceCapabilityManifest:
    contract_version: str
    status: str
    current_transport: str
    future_transport: str
    input_modes: tuple[str, ...]
    output_modes: tuple[str, ...]
    architecture_notes: tuple[str, ...]

    def as_dict(self) -> dict[str, object]:
        return {
            "contract_version": self.contract_version,
            "status": self.status,
            "current_transport": self.current_transport,
            "future_transport": self.future_transport,
            "input_modes": list(self.input_modes),
            "output_modes": list(self.output_modes),
            "architecture_notes": list(self.architecture_notes),
        }


def voice_capability_manifest() -> VoiceCapabilityManifest:
    return VoiceCapabilityManifest(
        contract_version="voice-poc-v1",
        status="browser_proof_of_concept",
        current_transport="form_post_to_existing_ask_pipeline",
        future_transport="realtime_session_adapter",
        input_modes=("text", "browser_speech_recognition"),
        output_modes=("text", "browser_speech_synthesis"),
        architecture_notes=(
            "Keep retrieval and answer generation independent of HTTP forms.",
            "Treat voice calls as a transport/session layer around the same legal answer boundary.",
            "Do not store raw audio by default; keep transcripts explicit and user-visible.",
            "Reserve a realtime adapter for turn-taking, interruptions, and streaming audio later.",
        ),
    )
