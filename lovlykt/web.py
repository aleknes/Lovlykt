from __future__ import annotations

from pathlib import Path

import uvicorn
from fastapi import FastAPI, Form, HTTPException, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from lovlykt.config import get_settings
from lovlykt.db import connect, init_db
from lovlykt.llm import LLMClient, LLMUnavailable
from lovlykt.retrieval import search

PACKAGE_DIR = Path(__file__).parent
templates = Jinja2Templates(directory=str(PACKAGE_DIR / "templates"))


def create_app() -> FastAPI:
    app = FastAPI(title="Lovlykt")
    app.mount("/static", StaticFiles(directory=str(PACKAGE_DIR / "static")), name="static")

    @app.get("/", response_class=HTMLResponse)
    def home(request: Request, q: str = "") -> HTMLResponse:
        results = []
        if q:
            settings = get_settings()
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

    @app.post("/ask", response_class=HTMLResponse)
    def ask(
        request: Request,
        question: str = Form(...),
        openai_api_key: str = Form(""),
    ) -> HTMLResponse:
        settings = get_settings()
        with connect(settings.database_url) as conn:
            init_db(conn)
            embedding = None
            answer = None
            error = None
            try:
                llm = LLMClient(settings, api_key=openai_api_key)
                embedding = llm.embed([question])[0]
            except LLMUnavailable:
                llm = None
                error = (
                    "OpenAI API-nøkkel mangler. Lim inn en nøkkel for dette spørsmålet, "
                    "eller sett OPENAI_API_KEY i .env. Viser søketreff uten AI-svar."
                )
            results = search(conn, question, embedding=embedding, limit=8)
            if llm:
                answer = llm.answer(question, results)
        return templates.TemplateResponse(
            request,
            "index.html",
            {
                "q": question,
                "results": results,
                "answer": answer,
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
        return templates.TemplateResponse(request, "architecture.html")

    return app


def run_server(host: str, port: int) -> None:
    uvicorn.run("lovlykt.web:create_app", factory=True, host=host, port=port, reload=True)
