from collections.abc import Sequence
from datetime import datetime
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.models.persistence import AnalysisORM, OverrideORM


class AnalysisRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def add(self, analysis: AnalysisORM) -> None:
        self._session.add(analysis)

    def get(self, analysis_id: UUID) -> AnalysisORM | None:
        return self._session.scalar(
            select(AnalysisORM)
            .where(AnalysisORM.id == analysis_id)
            .options(selectinload(AnalysisORM.overrides))
        )

    def list_for_process(self, process_id: UUID) -> list[AnalysisORM]:
        return list(
            self._session.scalars(
                select(AnalysisORM)
                .where(AnalysisORM.process_id == process_id)
                .options(selectinload(AnalysisORM.overrides))
                .order_by(AnalysisORM.created_at.desc())
            )
        )

    def latest_for_processes(self, process_ids: Sequence[UUID]) -> list[AnalysisORM]:
        """The newest analysis of each of ``process_ids`` that has one."""
        if not process_ids:
            return []
        newest = (
            select(AnalysisORM.process_id, func.max(AnalysisORM.created_at).label("created_at"))
            .where(AnalysisORM.process_id.in_(process_ids))
            .group_by(AnalysisORM.process_id)
            .subquery()
        )
        return list(
            self._session.scalars(
                select(AnalysisORM).join(
                    newest,
                    (AnalysisORM.process_id == newest.c.process_id)
                    & (AnalysisORM.created_at == newest.c.created_at),
                )
            )
        )

    def count_llm_requests_since(self, since: datetime) -> int:
        """Analyses that asked for the LLM since ``since``, whatever the outcome."""
        count = self._session.scalar(
            select(func.count())
            .select_from(AnalysisORM)
            .where(AnalysisORM.provider.is_not(None), AnalysisORM.created_at >= since)
        )
        return count or 0

    def add_override(self, override: OverrideORM) -> None:
        self._session.add(override)
