"""Queries for the audit log."""

import json
from collections.abc import Sequence
from dataclasses import dataclass

from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session

from robodocs.storage.sql.models import (
    AuditEvent,
)


@dataclass(frozen=True)
class AuditFilter:
    actor_id: int | None = None
    target_id: int | None = None
    event: str | None = None
    since: float | None = None
    until: float | None = None


class AuditRepository:
    def __init__(self, session: Session):
        self.session = session

    def record(
        self,
        event: str,
        *,
        ts: float,
        user_id: int | None = None,
        actor_id: int | None = None,
        actor_name: str | None = None,
        target_name: str | None = None,
        details: dict | None = None,
    ) -> AuditEvent:
        row = AuditEvent(
            ts=ts,
            event=event,
            user_id=user_id,
            actor_id=actor_id,
            actor_name=actor_name,
            target_name=target_name,
            details=json.dumps(details, sort_keys=True) if details else None,
        )
        self.session.add(row)
        self.session.flush()
        return row

    def latest(self, limit: int = 100, user_id: int | None = None) -> Sequence[AuditEvent]:
        query = select(AuditEvent).order_by(AuditEvent.id.desc()).limit(limit)
        if user_id is not None:
            query = query.where(AuditEvent.user_id == user_id)
        return self.session.scalars(query).all()

    def page(
        self, filters: AuditFilter, offset: int, limit: int
    ) -> tuple[Sequence[AuditEvent], int]:
        query = _audit_query(filters)
        total = self.session.scalar(select(func.count()).select_from(query.subquery()))
        rows = self.session.scalars(
            query.order_by(AuditEvent.id.desc()).offset(offset).limit(limit)
        ).all()
        return rows, total or 0

    def last_event(self, user_ids: Sequence[int], event: str) -> dict[int, float]:
        if not user_ids:
            return {}
        rows = self.session.execute(
            select(AuditEvent.user_id, func.max(AuditEvent.ts))
            .where(AuditEvent.user_id.in_(user_ids), AuditEvent.event == event)
            .group_by(AuditEvent.user_id)
        ).all()
        return dict(rows)


def _audit_query(filters: AuditFilter) -> Select:
    query = select(AuditEvent)
    if filters.actor_id is not None:
        query = query.where(AuditEvent.actor_id == filters.actor_id)
    if filters.target_id is not None:
        query = query.where(AuditEvent.user_id == filters.target_id)
    if filters.event is not None:
        query = query.where(AuditEvent.event == filters.event)
    if filters.since is not None:
        query = query.where(AuditEvent.ts >= filters.since)
    if filters.until is not None:
        query = query.where(AuditEvent.ts < filters.until)
    return query
