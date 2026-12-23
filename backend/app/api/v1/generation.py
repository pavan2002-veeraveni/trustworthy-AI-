import json

from fastapi import APIRouter
from fastapi.responses import StreamingResponse

from app.agents.orchestrator import Options, Orchestrator
from app.api.deps import Config, CurrentUser, Db, Limited, Llm, Paging
from app.core.errors import Forbidden, NotFound
from app.database.models import GenerationRun
from app.database.session import get_sessionmaker
from app.repositories import generation as repo
from app.schemas.api import GenerateRequest, envelope

router = APIRouter(prefix="/generation", tags=["generation"])


def options_from(settings, user_id: str | None = None) -> Options:
    return Options(temperature=settings.temperature, grounding_gate=settings.grounding_gate,
                   critic=settings.critic_enabled, user_id=user_id)


def _check_audience(user, audience: str) -> None:
    if user.role == "end-user" and audience != "end-user":
        raise Forbidden("End users can only generate release notes for the 'end-user' audience.")


@router.post("/generate", status_code=201, dependencies=[Limited])
def generate(body: GenerateRequest, db: Db, provider: Llm, settings: Config, user: CurrentUser):
    """Run the full pipeline. A rejected generation returns status "failed" with its history."""
    _check_audience(user, body.audience)
    run = Orchestrator(db, provider, settings, options_from(settings, user.id)).generate(body)
    return envelope(repo.run_detail(db, run))


@router.post("/stream", dependencies=[Limited])
def stream(body: GenerateRequest, provider: Llm, settings: Config, user: CurrentUser):
    """Server-Sent Events. Only the `final` event says whether the output was accepted."""
    _check_audience(user, body.audience)
    user_id = user.id

    def events():
        with get_sessionmaker()() as db:  # must outlive the request handler
            orchestrator = Orchestrator(db, provider, settings, options_from(settings, user_id))
            for name, data in orchestrator.events(body, stream=True):
                yield f"event: {name}\ndata: {json.dumps(data, default=str)}\n\n"

    return StreamingResponse(events(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@router.get("")
def list_runs(db: Db, paging: Paging, user: CurrentUser, status: str = ""):
    end_user_only = user.role == "end-user"
    rows, total = repo.list_runs(db, paging.q, status, paging.offset, paging.size,
                                 viewer_user_id=user.id, end_user_only=end_user_only)
    return envelope([repo.row(r, "retrieved") for r in rows], **paging.meta(total))


@router.get("/{generation_id}")
def get_run(generation_id: str, db: Db, user: CurrentUser):
    run = db.get(GenerationRun, generation_id)
    if not run:
        raise NotFound("Generation not found")
    if user.role == "end-user" and run.user_id != user.id and not (
        run.audience == "end-user" and run.status == "accepted"
    ):
        raise Forbidden("You are not authorized to view this generation run.")
    return envelope(repo.run_detail(db, run))
