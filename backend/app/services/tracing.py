"""Persist each agent step and export one structured JSON trace file per run."""
import json
import logging
import time
from pathlib import Path

from sqlalchemy.orm import Session

from app.core.logging import redact
from app.database.models import AgentTrace, GenerationRun
from app.repositories import generation as repo

log = logging.getLogger("app.trace")


class Tracer:
    def __init__(self, db: Session, run: GenerationRun, directory: Path):
        self.db, self.run, self.directory, self.step = db, run, directory, 0
        self._mark = time.perf_counter()

    def record(self, agent: str, status: str, input: dict, output: dict, error: str | None = None) -> None:
        self.step += 1
        elapsed = (time.perf_counter() - self._mark) * 1000
        self._mark = time.perf_counter()
        self.db.add(AgentTrace(run_id=self.run.id, step=self.step, agent=agent, status=status,
                               input=redact(input), output=redact(output),
                               error=redact(error), duration_ms=round(elapsed, 2)))
        self.db.commit()
        log.info("agent step", extra={"data": {"generation_id": self.run.id, "agent": agent,
                                               "status": status, "step": self.step}})

    def export(self) -> None:
        try:
            self.directory.mkdir(parents=True, exist_ok=True)
            path = self.directory / f"{self.run.id}.json"
            path.write_text(json.dumps(redact(repo.trace_document(self.db, self.run)), indent=2, default=str))
        except OSError:
            log.warning("could not write trace file", exc_info=True)
