from __future__ import annotations

import json
from pathlib import Path

import uvicorn
from fastapi import FastAPI, Form, HTTPException, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from lovlykt.config import Settings, get_settings
from lovlykt.db import connect, init_db
from lovlykt.learning import learning_tracker
from lovlykt.llm import ChatMessage, LLMClient, LLMUnavailable
from lovlykt.retrieval import search
from lovlykt.voice import voice_capability_manifest

PACKAGE_DIR = Path(__file__).parent
templates = Jinja2Templates(directory=str(PACKAGE_DIR / "templates"))
MAX_CHAT_MESSAGES = 10
MAX_CHAT_MESSAGE_CHARS = 4000
DEFAULT_ANSWER_MODELS = ("gpt-5.5", "gpt-5.4", "gpt-5.4-mini", "gpt-5.2")


def create_app() -> FastAPI:
    app = FastAPI(title="Lovlykt")
    app.mount("/static", StaticFiles(directory=str(PACKAGE_DIR / "static")), name="static")

    @app.get("/", response_class=HTMLResponse)
    def home(request: Request, q: str = "") -> HTMLResponse:
        results = []
        settings = get_settings()
        if q:
            with connect(settings.database_url) as conn:
                init_db(conn)
                results = search(conn, q, limit=8)
        return templates.TemplateResponse(
            request,
            "index.html",
            {
                "q": q,
                "results": results,
                "answer": None,
                "chat_history": [],
                "chat_history_json": "[]",
                "answer_models": _available_answer_models(settings),
                "selected_answer_model": _resolve_answer_model(settings, settings.openai_answer_model),
                "error": None,
            },
        )

    @app.get("/api/search")
    def api_search(q: str, limit: int = 8) -> dict:
        settings = get_settings()
        with connect(settings.database_url) as conn:
            init_db(conn)
            results = search(conn, q, limit=limit)
        return {"query": q, "results": [result.__dict__ for result in results]}

    @app.get("/api/voice/capabilities")
    def api_voice_capabilities() -> dict[str, object]:
        return voice_capability_manifest().as_dict()

    @app.post("/ask", response_class=HTMLResponse)
    def ask(
        request: Request,
        question: str = Form(...),
        openai_api_key: str = Form(""),
        chat_history: str = Form(""),
        answer_model: str = Form(""),
    ) -> HTMLResponse:
        settings = get_settings()
        selected_answer_model = _resolve_answer_model(settings, answer_model)
        history = _parse_chat_history(chat_history)
        retrieval_query = _retrieval_query(history, question)
        with connect(settings.database_url) as conn:
            init_db(conn)
            embedding = None
            answer = None
            error = None
            try:
                llm = LLMClient(settings, api_key=openai_api_key)
                embedding = llm.embed([retrieval_query])[0]
            except LLMUnavailable:
                llm = None
                error = (
                    "OpenAI API-nøkkel mangler. Lim inn en nøkkel for dette spørsmålet, "
                    "eller sett OPENAI_API_KEY i .env. Viser søketreff uten AI-svar."
                )
            results = search(conn, retrieval_query, embedding=embedding, limit=8)
            if llm:
                answer = llm.answer(
                    question,
                    results,
                    history=history,
                    model=selected_answer_model,
                )
        updated_history = [*history, ChatMessage(role="user", content=question.strip())]
        if answer:
            updated_history.append(ChatMessage(role="assistant", content=answer))
        updated_history = updated_history[-MAX_CHAT_MESSAGES:]
        return templates.TemplateResponse(
            request,
            "index.html",
            {
                "q": question,
                "results": results,
                "answer": answer,
                "chat_history": updated_history,
                "chat_history_json": _serialize_chat_history(updated_history),
                "answer_models": _available_answer_models(settings),
                "selected_answer_model": selected_answer_model,
                "error": error,
            },
        )

    @app.get("/articles/{article_id}", response_class=HTMLResponse)
    def article_detail(request: Request, article_id: int) -> HTMLResponse:
        settings = get_settings()
        with connect(settings.database_url) as conn:
            init_db(conn)
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT la.*, d.title AS document_title, d.short_title, d.dok_id,
                           d.ref_id, d.legal_area, d.last_change_in_force
                    FROM legal_articles la
                    JOIN documents d ON d.id = la.document_id
                    WHERE la.id = %s
                    """,
                    (article_id,),
                )
                article = cur.fetchone()
                if not article:
                    raise HTTPException(status_code=404, detail="Article not found")
                cur.execute(
                    "SELECT href, label, target_type FROM article_links WHERE article_id = %s",
                    (article_id,),
                )
                links = cur.fetchall()
        return templates.TemplateResponse(
            request,
            "article.html",
            {"request": request, "article": article, "links": links},
        )

    @app.get("/architecture", response_class=HTMLResponse)
    def architecture(request: Request) -> HTMLResponse:
        return templates.TemplateResponse(
            request,
            "architecture.html",
            {"voice_capabilities": voice_capability_manifest()},
        )

    @app.get("/learning", response_class=HTMLResponse)
    def learning(request: Request) -> HTMLResponse:
        return templates.TemplateResponse(
            request,
            "learning.html",
            {"tracker": learning_tracker()},
        )

    @app.get("/voice", response_class=HTMLResponse)
    def voice(request: Request) -> HTMLResponse:
        settings = get_settings()
        return templates.TemplateResponse(
            request,
            "voice.html",
            {
                "answer_models": _available_answer_models(settings),
                "selected_answer_model": _resolve_answer_model(
                    settings, settings.openai_answer_model
                ),
                "voice_capabilities": voice_capability_manifest(),
            },
        )

    return app


def _parse_chat_history(raw_history: str) -> list[ChatMessage]:
    if not raw_history:
        return []
    try:
        decoded = json.loads(raw_history)
    except json.JSONDecodeError:
        return []
    if not isinstance(decoded, list):
        return []

    messages: list[ChatMessage] = []
    for item in decoded:
        if not isinstance(item, dict):
            continue
        role = item.get("role")
        content = item.get("content")
        if role not in {"user", "assistant"} or not isinstance(content, str):
            continue
        cleaned = content.strip()[:MAX_CHAT_MESSAGE_CHARS]
        if cleaned:
            messages.append(ChatMessage(role=role, content=cleaned))
    return messages[-MAX_CHAT_MESSAGES:]


def _retrieval_query(history: list[ChatMessage], question: str) -> str:
    recent_user_messages = [
        message.content for message in history if message.role == "user"
    ][-3:]
    return "\n".join([*recent_user_messages, question])


def _serialize_chat_history(history: list[ChatMessage]) -> str:
    return json.dumps([message.__dict__ for message in history], ensure_ascii=False)


def _available_answer_models(settings: Settings) -> tuple[str, ...]:
    configured = settings.openai_answer_model.strip()
    models = list(DEFAULT_ANSWER_MODELS)
    if configured and configured not in models:
        models.insert(0, configured)
    return tuple(models)


def _resolve_answer_model(settings: Settings, requested_model: str) -> str:
    requested_model = requested_model.strip()
    if requested_model in _available_answer_models(settings):
        return requested_model
    configured = settings.openai_answer_model.strip()
    return configured or _available_answer_models(settings)[0]


def run_server(host: str, port: int) -> None:
    uvicorn.run("lovlykt.web:create_app", factory=True, host=host, port=port, reload=True)
