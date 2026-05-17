from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class LearningItem:
    topic: str
    status: str
    evidence: str
    next_step: str


@dataclass(frozen=True)
class LearningTracker:
    goal: str
    standard_note: str
    items: tuple[LearningItem, ...]


def learning_tracker() -> LearningTracker:
    return LearningTracker(
        goal=(
            "Bygg en liten, lokal juridisk AI-assistent som viser hele veien fra "
            "datainntak til kildebasert svar, samtidig som hvert LLM/RAG-mønster "
            "kan forklares, testes og byttes ut."
        ),
        standard_note=(
            "Terminologien følger 2026-bruk: retrieval, embeddings, vector store, "
            "hybrid search, grounded answer generation, tool calling, MCP og "
            "realtime transport holdes adskilt som egne lag."
        ),
        items=(
            LearningItem(
                topic="Basic LLM usage",
                status="Check",
                evidence="Ask-modus sender et kildeprompt til OpenAI Responses API og viser et norsk svar.",
                next_step="Legg til strukturert output for mer maskinlesbare svar og feilhåndtering.",
            ),
            LearningItem(
                topic="Prompting and grounding",
                status="Check",
                evidence="Systemprompten begrenser svaret til KILDER og krever juridisk forbehold.",
                next_step="Evaluer om modellen faktisk nekter når kildene ikke dekker spørsmålet.",
            ),
            LearningItem(
                topic="Embeddings",
                status="Check",
                evidence="Lovtekster embeddes med OpenAI embedding-modell og lagres i pgvector.",
                next_step="Mål recall per embedding-modell og vurder nyere flerspraklige modeller.",
            ),
            LearningItem(
                topic="Vector store",
                status="Check",
                evidence="Postgres + pgvector fungerer som lokal vector store for semantisk søk.",
                next_step="Legg til metadatafiltre for rettsområde, dato og dokumenttype.",
            ),
            LearningItem(
                topic="Keyword/BM25-style retrieval",
                status="Check",
                evidence="Postgres fulltekstsøk brukes sammen med juridiske referanseboosts.",
                next_step="Sammenlign ranking med mer eksplisitt BM25/semantic-ranker-oppsett.",
            ),
            LearningItem(
                topic="Hybrid search",
                status="Check",
                evidence="Eksakt referanse, fulltekst og vektorsøk flettes i samme resultatrangering.",
                next_step="Bytt enkel scorefletting mot reciprocal rank fusion og terskelstyring.",
            ),
            LearningItem(
                topic="Classic two-step RAG",
                status="Check",
                evidence="Appen henter relevante lovpassasjer først og genererer deretter et kildebasert svar.",
                next_step="Logg prompt, hentede kilder og modellrespons for evaluerbarhet.",
            ),
            LearningItem(
                topic="Agentic retrieval",
                status="Partial",
                evidence="Samtalehistorikk brukes i retrieval-query, men LLM-en planlegger ikke egne delspørringer.",
                next_step="La en agent velge mellom referansesøk, hybrid søk og metadatafiltre som verktøy.",
            ),
            LearningItem(
                topic="Tool calling",
                status="Partial",
                evidence="Søkefunksjonen er isolert nok til å pakkes som et tool, men modellen kaller den ikke selv.",
                next_step="Eksponer search som et eksplisitt tool med schema, inputvalidering og kildeproveniens.",
            ),
            LearningItem(
                topic="Realtime interactions",
                status="Partial",
                evidence="Tale-PoC bruker browser speech recognition/synthesis rundt samme Ask-pipeline.",
                next_step="Legg til realtime session-adapter for avbrudd, tur-taking og streaming audio.",
            ),
            LearningItem(
                topic="MCP interface",
                status="Planned",
                evidence="Arkitekturen reserverer MCP som senere integrasjonslag, men server finnes ikke ennå.",
                next_step="Publiser Lovlykt-søk som en MCP tool-server med tydelige capability-kontrakter.",
            ),
            LearningItem(
                topic="Evaluation",
                status="Partial",
                evidence="CLI har eval-kommando for sammenligning av retrieval-modi på lagrede queries.",
                next_step="Legg til gullsett, citation accuracy, faithfulness og regression tracking.",
            ),
            LearningItem(
                topic="Safety and legal UX",
                status="Partial",
                evidence="UI og prompt sier at dette er juridisk informasjon, ikke rådgivning.",
                next_step="Legg til usikkerhetsmarkører, fakta-spørsmål og tydeligere grensetilfeller.",
            ),
        ),
    )
