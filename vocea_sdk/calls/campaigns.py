from __future__ import annotations

from typing import Any, Iterator, Mapping, Sequence

from .._http import Transport
from .._pagination import paginate_cursor
from .._unset import UNSET, Unset, drop_unset
from .models import CallsCampaign, CallsCampaignPage, CallsCampaignProgress
from .reference import q, ws_path


class CampaignsResource:
    """Campañas (`calls:read`; el resto pide `calls:write`)."""

    def __init__(self, transport: Transport) -> None:
        self._t = transport

    def _path(self, workspace_id: str, campaign_id: str | None = None, suffix: str = "") -> str:
        tail = f"/{q(campaign_id)}" if campaign_id is not None else ""
        return ws_path(workspace_id, f"/campaigns{tail}{suffix}")

    def list(
        self,
        workspace_id: str,
        *,
        status: str | None = None,
        cursor: str | None = None,
        limit: int | None = None,
        timeout: float | None = None,
    ) -> CallsCampaignPage:
        """`status` ∈ draft, scheduled, running, paused, completed, cancelled."""
        data = self._t.request(
            "calls",
            "GET",
            self._path(workspace_id),
            query={"status": status, "cursor": cursor, "limit": limit},
            timeout=timeout,
        )
        return CallsCampaignPage.from_dict(data)

    def list_all(
        self, workspace_id: str, *, status: str | None = None, limit: int = 200
    ) -> Iterator[CallsCampaign]:
        def fetch(cursor: str | None):  # type: ignore[no-untyped-def]
            p = self.list(workspace_id, status=status, cursor=cursor, limit=limit)
            return p.campaigns, p.next_cursor

        return paginate_cursor(fetch)

    def get(
        self, workspace_id: str, campaign_id: str, *, timeout: float | None = None
    ) -> CallsCampaign:
        data = self._t.request(
            "calls", "GET", self._path(workspace_id, campaign_id), timeout=timeout
        )
        return CallsCampaign.from_dict(data)

    def create(
        self,
        workspace_id: str,
        *,
        name: str,
        agent_id: str,
        window_tz: str | Unset = UNSET,
        window_days: Sequence[int] | Unset = UNSET,
        window_start: str | Unset = UNSET,
        window_end: str | Unset = UNSET,
        max_concurrency: int | Unset = UNSET,
        calls_per_minute: int | Unset = UNSET,
        retry_delays_s: Sequence[int] | Unset = UNSET,
        source: str | Unset = UNSET,
        schedule: Mapping[str, Any] | None | Unset = UNSET,
        timeout: float | None = None,
    ) -> CallsCampaign:
        """Crea una campaña en borrador.

        `window_days` son enteros de 0 a 6 (0 = domingo; Calls rechaza el domingo
        con `sunday_not_allowed`, así que van de 1 a 6)."""
        body = drop_unset(
            name=name,
            agent_id=agent_id,
            window_tz=window_tz,
            window_days=window_days,
            window_start=window_start,
            window_end=window_end,
            max_concurrency=max_concurrency,
            calls_per_minute=calls_per_minute,
            retry_delays_s=retry_delays_s,
            source=source,
            schedule=schedule,
        )
        data = self._t.request(
            "calls", "POST", self._path(workspace_id), json=body, timeout=timeout
        )
        return CallsCampaign.from_dict(data)

    def update(
        self,
        workspace_id: str,
        campaign_id: str,
        *,
        name: str | Unset = UNSET,
        agent_id: str | Unset = UNSET,
        window_tz: str | Unset = UNSET,
        window_days: Sequence[int] | Unset = UNSET,
        window_start: str | Unset = UNSET,
        window_end: str | Unset = UNSET,
        max_concurrency: int | Unset = UNSET,
        calls_per_minute: int | Unset = UNSET,
        retry_delays_s: Sequence[int] | Unset = UNSET,
        source: str | Unset = UNSET,
        schedule: Mapping[str, Any] | None | Unset = UNSET,
        timeout: float | None = None,
    ) -> CallsCampaign:
        """Cambio parcial (`PATCH`). `window_days`: enteros 0-6, 0 = domingo y
        Calls lo rechaza (`sunday_not_allowed`). `schedule`: ausente conserva, `None`
        hereda el del espacio, un mapa lo reemplaza. Sin ningún campo, la API
        responde `422 empty_patch`."""
        body = drop_unset(
            name=name,
            agent_id=agent_id,
            window_tz=window_tz,
            window_days=window_days,
            window_start=window_start,
            window_end=window_end,
            max_concurrency=max_concurrency,
            calls_per_minute=calls_per_minute,
            retry_delays_s=retry_delays_s,
            source=source,
            schedule=schedule,
        )
        data = self._t.request(
            "calls",
            "PATCH",
            self._path(workspace_id, campaign_id),
            json=body,
            timeout=timeout,
        )
        return CallsCampaign.from_dict(data)

    def delete(self, workspace_id: str, campaign_id: str, *, timeout: float | None = None) -> None:
        self._t.request("calls", "DELETE", self._path(workspace_id, campaign_id), timeout=timeout)

    def start(
        self,
        workspace_id: str,
        campaign_id: str,
        *,
        start_at: str | None = None,
        timeout: float | None = None,
    ) -> CallsCampaign:
        """Arranca la campaña (RFC 3339, máx. 30 días). **Gasta saldo.**"""
        data = self._t.request(
            "calls",
            "POST",
            self._path(workspace_id, campaign_id, "/start"),
            json={"start_at": start_at} if start_at is not None else None,
            timeout=timeout,
        )
        return CallsCampaign.from_dict(data)

    def _action(
        self, workspace_id: str, campaign_id: str, action: str, timeout: float | None
    ) -> CallsCampaign:
        data = self._t.request(
            "calls",
            "POST",
            self._path(workspace_id, campaign_id, f"/{action}"),
            timeout=timeout,
        )
        return CallsCampaign.from_dict(data)

    def pause(
        self, workspace_id: str, campaign_id: str, *, timeout: float | None = None
    ) -> CallsCampaign:
        return self._action(workspace_id, campaign_id, "pause", timeout)

    def resume(
        self, workspace_id: str, campaign_id: str, *, timeout: float | None = None
    ) -> CallsCampaign:
        """Reanuda la campaña. **Gasta saldo.**"""
        return self._action(workspace_id, campaign_id, "resume", timeout)

    def cancel(
        self, workspace_id: str, campaign_id: str, *, timeout: float | None = None
    ) -> CallsCampaign:
        return self._action(workspace_id, campaign_id, "cancel", timeout)

    def progress(
        self, workspace_id: str, campaign_id: str, *, timeout: float | None = None
    ) -> CallsCampaignProgress:
        data = self._t.request(
            "calls",
            "GET",
            self._path(workspace_id, campaign_id, "/progress"),
            timeout=timeout,
        )
        return CallsCampaignProgress.from_dict(data)
