"""FastAPI application. The local demo serves this API and the static console."""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles

from aegis import __version__
from aegis.api.schemas import QueryIn, QueryOut
from aegis.config import Settings, get_settings
from aegis.runtime import build_orchestrator


def create_app(settings: Settings | None = None) -> FastAPI:
    active = settings or get_settings()
    orchestrator = build_orchestrator(active)
    app = FastAPI(
        title="Aegis",
        version=__version__,
        summary="Governed emissions agent. Local demo uses a simulated model.",
    )
    app.state.settings = active
    app.state.orchestrator = orchestrator

    @app.get("/health")
    def health() -> dict[str, object]:
        return {
            "status": "ok",
            "version": __version__,
            "llm_mode": active.llm_mode,
            "data_backend": active.data_backend,
            "rag_mode": active.rag_mode,
            "model": orchestrator.model_name,
            "simulated": active.simulated,
            "region": active.region,
            "allowed_regions": list(active.allowed_regions),
        }

    @app.get("/v1/meta")
    def meta() -> dict[str, object]:
        return health()

    @app.post("/v1/agent/query", response_model=QueryOut)
    def query(body: QueryIn) -> QueryOut:
        result = orchestrator.run(body.message, body.project_id, body.user_id, body.region)
        if result.decision == "error":
            raise HTTPException(status_code=503, detail=result.answer)
        return QueryOut(
            request_id=result.request_id,
            decision=result.decision,
            answer=result.answer,
            simulated=result.simulated,
            model=result.model,
            refusal_id=result.refusal_id,
            refusal_reason=result.refusal_reason,
            redactions=result.redactions,
            redacted_message=result.redacted_message,
            citations=result.citations,
            trace=result.trace,
            prompt_tokens=result.prompt_tokens,
            output_tokens=result.output_tokens,
            flags=result.flags,
        )

    @app.get("/v1/audit/summary")
    def audit_summary() -> dict[str, object]:
        return orchestrator.audit.summary()

    site = Path(active.root) / "site"
    if site.is_dir():
        app.mount("/", StaticFiles(directory=site, html=True), name="site")
    return app


app = create_app()
