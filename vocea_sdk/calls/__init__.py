"""Espacio de nombres `calls`: llamadas de voz automáticas."""

from __future__ import annotations

from .._http import Transport
from .callbacks import CallbacksResource
from .calls import CallsResource
from .campaigns import CampaignsResource
from .imports import ImportsResource
from .models import (
    CallsActor,
    CallsAgent,
    CallsAnalysisField,
    CallsCall,
    CallsCallback,
    CallsCallbackPage,
    CallsCallCreated,
    CallsCallDetail,
    CallsCallerIdNumber,
    CallsCallerIds,
    CallsCallPage,
    CallsCallSchedule,
    CallsCampaign,
    CallsCampaignPage,
    CallsCampaignProgress,
    CallsCaptureField,
    CallsCountry,
    CallsCreateOrdersResult,
    CallsDataDeclaration,
    CallsImport,
    CallsMetrics,
    CallsNote,
    CallsNotePage,
    CallsOrder,
    CallsOrderDetail,
    CallsOrderPage,
    CallsOrderResult,
    CallsOrderSummary,
    CallsPendingBySchedule,
    CallsRecordingLink,
    CallsRecordingState,
    CallsTemplate,
    CallsVoice,
    CallsWorkspace,
    CallsWorkspaceCountry,
    CallsWorkspaceSummary,
)
from .notes import NotesResource
from .orders import CallsDataDeclarationAcceptance, CallsOrderInput, OrdersResource
from .reference import (
    AgentsResource,
    CallerIdsResource,
    CountriesResource,
    MetricsResource,
    ScheduleResource,
    TemplatesResource,
    VoicesResource,
    WorkspacesResource,
)

__all__ = [
    "Calls",
    "CallsActor",
    "CallsAgent",
    "CallsAnalysisField",
    "CallsCall",
    "CallsCallback",
    "CallsCallbackPage",
    "CallsCallCreated",
    "CallsCallDetail",
    "CallsCallerIdNumber",
    "CallsCallerIds",
    "CallsCallPage",
    "CallsCallSchedule",
    "CallsCampaign",
    "CallsCampaignPage",
    "CallsCampaignProgress",
    "CallsCaptureField",
    "CallsCountry",
    "CallsCreateOrdersResult",
    "CallsDataDeclaration",
    "CallsDataDeclarationAcceptance",
    "CallsImport",
    "CallsMetrics",
    "CallsNote",
    "CallsNotePage",
    "CallsOrder",
    "CallsOrderDetail",
    "CallsOrderInput",
    "CallsOrderPage",
    "CallsOrderResult",
    "CallsOrderSummary",
    "CallsPendingBySchedule",
    "CallsRecordingLink",
    "CallsRecordingState",
    "CallsTemplate",
    "CallsVoice",
    "CallsWorkspace",
    "CallsWorkspaceCountry",
    "CallsWorkspaceSummary",
]


class Calls:
    """`vocea.calls`. Casi todo cuelga de un espacio de trabajo: el primer
    argumento de esos métodos es `workspace_id`."""

    def __init__(self, transport: Transport) -> None:
        self._t = transport
        self.templates = TemplatesResource(transport)
        self.countries = CountriesResource(transport)
        self.workspaces = WorkspacesResource(transport)
        self.agents = AgentsResource(transport)
        self.voices = VoicesResource(transport)
        self.metrics = MetricsResource(transport)
        self.caller_ids = CallerIdsResource(transport)
        self.schedule = ScheduleResource(transport)
        self.calls = CallsResource(transport)
        self.campaigns = CampaignsResource(transport)
        self.orders = OrdersResource(transport)
        self.imports = ImportsResource(transport)
        self.callbacks = CallbacksResource(transport)
        self.notes = NotesResource(transport)

    def data_declaration(self, *, timeout: float | None = None) -> CallsDataDeclaration:
        """Versión y texto vigentes de la declaración de datos (cualquier ámbito
        `calls:*`). El SDK nunca la acepta por la persona."""
        data = self._t.request("calls", "GET", "/data-declaration", timeout=timeout)
        return CallsDataDeclaration.from_dict(data)
