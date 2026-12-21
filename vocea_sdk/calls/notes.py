from __future__ import annotations

from typing import Iterator

from .._http import Transport
from .._pagination import paginate_cursor
from .models import CallsNote, CallsNotePage
from .reference import q, ws_path


class NotesResource:
    """Notas de las llamadas (`calls:transcripts.read`)."""

    def __init__(self, transport: Transport) -> None:
        self._t = transport

    def list(
        self,
        workspace_id: str,
        *,
        status: str | None = None,
        reason: str | None = None,
        campaign_id: str | None = None,
        cursor: str | None = None,
        limit: int | None = None,
        timeout: float | None = None,
    ) -> CallsNotePage:
        """`status` ∈ pending, resolved, dismissed."""
        data = self._t.request(
            "calls",
            "GET",
            ws_path(workspace_id, "/notes"),
            query={
                "status": status,
                "reason": reason,
                "campaign_id": campaign_id,
                "cursor": cursor,
                "limit": limit,
            },
            timeout=timeout,
        )
        return CallsNotePage.from_dict(data)

    def list_all(
        self,
        workspace_id: str,
        *,
        status: str | None = None,
        reason: str | None = None,
        campaign_id: str | None = None,
        limit: int = 200,
    ) -> Iterator[CallsNote]:
        def fetch(cursor: str | None):  # type: ignore[no-untyped-def]
            p = self.list(
                workspace_id,
                status=status,
                reason=reason,
                campaign_id=campaign_id,
                cursor=cursor,
                limit=limit,
            )
            return p.items, p.next_cursor

        return paginate_cursor(fetch)

    def get(self, workspace_id: str, note_id: str, *, timeout: float | None = None) -> CallsNote:
        data = self._t.request(
            "calls", "GET", ws_path(workspace_id, f"/notes/{q(note_id)}"), timeout=timeout
        )
        return CallsNote.from_dict(data)
