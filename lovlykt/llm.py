from __future__ import annotations

from collections.abc import Sequence

from openai import OpenAI

from lovlykt.config import Settings
from lovlykt.models import SearchResult


class LLMUnavailable(RuntimeError):
    pass


class LLMClient:
    def __init__(self, settings: Settings, api_key: str | None = None):
        resolved_api_key = (api_key or settings.openai_api_key or "").strip()
        if not resolved_api_key:
            raise LLMUnavailable("OPENAI_API_KEY is not configured.")
        self.settings = settings
        self.client = OpenAI(api_key=resolved_api_key)

    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        if not texts:
            return []
        response = self.client.embeddings.create(
            model=self.settings.openai_embedding_model,
            input=list(texts),
            encoding_format="float",
        )
        return [item.embedding for item in response.data]

    def answer(self, question: str, results: Sequence[SearchResult]) -> str:
        context = "\n\n".join(
            (
                f"[{idx}] {result.document_title} {result.heading}\n"
                f"Citation: {result.lovdata_url}\n"
                f"Text: {result.snippet}"
            )
            for idx, result in enumerate(results, start=1)
        )
        prompt = f"""
Du er Lovlykt, en norsk juridisk informasjonsassistent. Du skal ikke gi juridisk
rådgivning, men forklare relevante lovbestemmelser i vanlig norsk.

Regler:
- Svar bare basert på KILDER.
- Ta med presise sitater/henvisninger som Lovdata-IDer fra kildene.
- Si tydelig fra hvis fakta mangler.
- Hvis spørsmålet trenger avklaringer, start med inntil tre korte spørsmål og gi
  eventuelt en forsiktig foreløpig vurdering.
- Avslutt med: "Dette er juridisk informasjon, ikke juridisk rådgivning."

SPØRSMÅL:
{question}

KILDER:
{context}
"""
        response = self.client.responses.create(
            model=self.settings.openai_answer_model,
            input=prompt,
        )
        return response.output_text
