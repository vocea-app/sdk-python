from __future__ import annotations

from typing import Iterator, Sequence

from .._http import Transport
from .._pagination import paginate_cursor
from .._unset import UNSET, Unset, drop_unset
from .models import CallsCallback, CallsCallbackPage, CallsPendingBySchedule
from .reference import q, ws_path


class CallbacksResource:
    """Rellamadas (`calls:read`; crear, reprogramar y cancelar piden `calls:write`)."""

    def __init__(self, transport: Transport) -> None:
        self._t = transport

    def list(
        self,
        workspace_id: str,
        *,
        from_: str | None = None,
        to: str | None = None,
        status: str | Sequence[str] | None = None,
        purpose: str | None = None,
        campaign_id: str | None = None,
        created_by: str | None = None,
        cursor: str | None = None,
        limit: int | None = None,
        timeout: float | None = None,
    ) -> CallsCallbackPage:
        """`status` puede ser una lista: viaja separada por comas. El campo
        `note` de cada rellamada exige `calls:transcripts.read`."""
        if status is not None and not isinstance(status, str):
            status = ",".join(status)
        data = self._t.request(
            "calls",
            "GET",
            ws_path(workspace_id, "/callbacks"),
            query={
                "from": from_,
                "to": to,
                "status": status,
                "purpose": purpose,
                "campaign_id": campaign_id,
                "created_by": created_by,
                "cursor": cursor,
                "limit": limit,
            },
            timeout=timeout,
        )
        return CallsCallbackPage.from_dict(data)

    def list_all(
        self,
        workspace_id: str,
        *,
        from_: str | None = None,
        to: str | None = None,
        status: str | Sequence[str] | None = None,
        purpose: str | None = None,
        campaign_id: str | None = None,
        created_by: str | None = None,
        limit: int = 200,
    ) -> Iterator[CallsCallback]:
        def fetch(cursor: str | None):  # type: ignore[no-untyped-def]
            p = self.list(
                workspace_id,
                from_=from_,
                to=to,
                status=status,
                purpose=purpose,
                campaign_id=campaign_id,
                created_by=created_by,
                cursor=cursor,
                limit=limit,
            )
            return p.items, p.next_cursor

        return paginate_cursor(fetch)

    def get(
        self, workspace_id: str, callback_id: str, *, timeout: float | None = None
    ) -> CallsCallback:
        data = self._t.request(
            "calls",
            "GET",
            ws_path(workspace_id, f"/callbacks/{q(callback_id)}"),
            timeout=timeout,
        )
        return CallsCallback.from_dict(data)

    def create(
        self,
        workspace_id: str,
        *,
        origin_call_id: str,
        local_date: str,
        local_time: str,
        note: str | Unset = UNSET,
        timeout: float | None = None,
    ) -> CallsCallback:
        """Programa una rellamada (`local_date` `YYYY-MM-DD`, `local_time`
        `HH:MM`, hora local del espacio). La API corta `note` a 200 caracteres."""
        body = drop_unset(
            origin_call_id=origin_call_id,
            local_date=local_date,
            local_time=local_time,
            note=note,
        )
        data = self._t.request(
            "calls",
            "POST",
            ws_path(workspace_id, "/callbacks"),
            json=body,
            timeout=timeout,
        )
        return CallsCallback.from_dict(data)

    def reschedule(
        self,
        workspace_id: str,
        callback_id: str,
        *,
        local_date: str,
        local_time: str,
        timeout: float | None = None,
    ) -> CallsCallback:
        data = self._t.request(
            "calls",
            "PATCH",
            ws_path(workspace_id, f"/callbacks/{q(callback_id)}"),
            json={"local_date": local_date, "local_time": local_time},
            timeout=timeout,
        )
        return CallsCallback.from_dict(data)

    def cancel(
        self,
        workspace_id: str,
        callback_id: str,
        *,
        reason: str | None = None,
        timeout: float | None = None,
    ) -> CallsCallback:
        """`reason` ∈ handled, person_declined, wrong_number, other."""
        data = self._t.request(
            "calls",
            "POST",
            ws_path(workspace_id, f"/callbacks/{q(callback_id)}/cancel"),
            json={"reason": reason} if reason is not None else None,
            timeout=timeout,
        )
        return CallsCallback.from_dict(data)

    def pending_by_schedule(
        self, workspace_id: str, *, timeout: float | None = None
    ) -> CallsPendingBySchedule:
        data = self._t.request(
            "calls",
            "GET",
            ws_path(workspace_id, "/pending-by-schedule"),
            timeout=timeout,
        )
        return CallsPendingBySchedule.from_dict(data)
