"""Modelos de Calls (snake_case en el cable).

Las respuestas de Calls pasan por una lista blanca de campos según los ámbitos
de la clave. Se tipan los campos habituales; lo anidado que no se tipa queda
como mapa libre (`dict`) y, entero, en `raw`. Los importes son cadenas
decimales y los instantes, cadenas RFC 3339.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .._models import Model

Obj = dict[str, Any]


@dataclass
class CallsDataDeclaration(Model):
    version: str
    text: str


@dataclass
class CallsTemplate(Model):
    id: str
    title: str


@dataclass
class CallsCountry(Model):
    code: str
    name: str
    dial_prefix: str
    price_per_min_usd: str


@dataclass
class CallsWorkspaceCountry(Model):
    code: str
    name: str
    dial_prefix: str


@dataclass
class CallsWorkspace(Model):
    id: str
    name: str
    status: str
    active: bool
    caller_id: str | None
    created_at: str
    country: CallsWorkspaceCountry
    recording_enabled: bool
    recording_retention_days: int | None
    human_call_max_minutes: int | None

    _nested = {"country": (CallsWorkspaceCountry, False)}


@dataclass
class CallsWorkspaceSummary(CallsWorkspace):
    agent_count: int
    call_count: int


@dataclass
class CallsCaptureField(Model):
    key: str
    label: str
    description: str
    required: bool


@dataclass
class CallsAnalysisField(Model):
    key: str
    label: str
    description: str
    type: str  # text | bool | enum
    options: list[str]


@dataclass
class CallsAgent(Model):
    id: str
    name: str
    voice_id: str
    backup_voice_id: str | None
    tools: list[str]
    max_duration_s: int
    speaking_rate: float
    capture_fields: list[CallsCaptureField]
    analysis_fields: list[CallsAnalysisField]
    template_id: str | None
    purpose: str
    created_at: str
    updated_at: str
    # Solo al crear o reemplazar:
    prompt: str | None
    sample_variables: dict[str, str] | None

    _nested = {
        "capture_fields": (CallsCaptureField, True),
        "analysis_fields": (CallsAnalysisField, True),
    }


@dataclass
class CallsVoice(Model):
    id: str
    kind: str  # own | catalog | public
    name: str
    language: str | None
    gender: str | None
    description: str | None
    legacy_id: str | None


@dataclass
class CallsMetrics(Model):
    from_: str
    to: str
    tz: str
    totals: Obj
    by_purpose: list[Obj]
    by_day: list[Obj]
    shortfall_reasons: list[Obj]
    changed_data: list[Obj]
    captures: list[Obj]
    transfers: Obj


@dataclass
class CallsCallerIdNumber(Model):
    id: str
    e164: str


@dataclass
class CallsCallerIds(Model):
    numbers: list[CallsCallerIdNumber]
    workspace_caller_id: str | None
    scheduling: Obj

    _nested = {"numbers": (CallsCallerIdNumber, True)}


@dataclass
class CallsCallSchedule(Model):
    schedule: Obj | None  # {slots: [{days, from, to}]}
    effective_schedule: Obj
    source: str
    country_code: str
    country_name: str
    timezone: str
    now: str
    schedule_open_now: bool
    next_open_at: str | None
    next_open_spoken: str | None
    next_openings: list[Obj]
    upcoming_holidays: list[Obj]
    country_schedule: Obj


@dataclass
class CallsActor(Model):
    user_id: str
    email: str


@dataclass
class CallsCall(Model):
    id: str
    agent_id: str
    agent_name: str
    purpose: str
    status: str
    kind: str
    channel: str
    end_reason: str | None
    reason: str | None
    origin: str | None
    origin_technical: str | None
    cancellable: bool
    to_masked: str | None
    charge: str | None
    contacted: bool | None
    outcome: str | None
    outcome_pct: float | None
    false_interruptions: int
    turn_count: int
    capture_count: int
    capture_filled: int
    required_missing: int
    data_changed: bool | None
    transferred: bool | None
    handoff_seconds: float | None
    retry_no: int | None
    next_retry_at: str | None
    dial_round: int | None
    duration_s: float | None
    started_at: str | None
    ended_at: str | None
    created_at: str
    has_recording: bool
    has_transcript: bool
    next_callback: Obj | None
    created_by: CallsActor

    _nested = {"created_by": (CallsActor, False)}


@dataclass
class CallsCallPage(Model):
    calls: list[CallsCall]
    total: int
    limit: int
    offset: int

    _nested = {"calls": (CallsCall, True)}


@dataclass
class CallsRecordingState(Model):
    status: str  # none | processing | ready | deleted
    duration_ms: int | None


@dataclass
class CallsCallDetail(Model):
    id: str
    workspace_id: str
    country_code: str
    channel: str
    agent_id: str
    agent_name: str
    status: str
    kind: str
    charge: str | None
    to_masked: str | None
    cancellable: bool
    template_id: str | None
    purpose: str
    contacted: bool | None
    outcome: str | None
    outcome_pct: float | None
    end_reason: str | None
    false_interruptions: int
    started_at: str | None
    ended_at: str | None
    created_at: str
    transferred: bool | None
    handoff_seconds: float | None
    retry_no: int | None
    next_retry_at: str | None
    dial_round: int | None
    voice_preparing: bool
    has_recording: bool
    has_transcript: bool
    recording: CallsRecordingState
    created_by: CallsActor
    captures: list[Obj]
    data: list[Obj]
    analysis: Obj
    quality: Obj
    do_not_call: Obj
    human: Obj
    callback: Obj | None
    individual: Obj | None
    # Solo con calls:transcripts.read:
    variables: Any
    options: Any
    turns: Any
    situations: Any
    transfers: Any
    notes: Any

    _nested = {
        "recording": (CallsRecordingState, False),
        "created_by": (CallsActor, False),
    }


@dataclass
class CallsCallCreated(Model):
    id: str
    kind: str
    status: str
    channel: str
    agent_name: str
    to_masked: str | None
    end_reason: str | None
    cancellable: bool
    created_at: str
    retry_no: int | None
    next_retry_at: str | None
    dial_round: int | None
    voice_preparing: bool
    scheduled: bool | None
    callback: Obj | None
    # Del SDK (cabecera `Idempotency-Key` / `Idempotency-Replayed`):
    idempotency_key: str | None
    replayed: bool


@dataclass
class CallsRecordingLink(Model):
    url: str
    expires_at: str


@dataclass
class CallsCampaign(Model):
    id: str
    agent_id: str
    name: str
    status: str
    window_tz: str
    window_days: list[int]  # 0-6, 0 = domingo (Calls rechaza el domingo)
    window_start: str
    window_end: str
    max_concurrency: int
    calls_per_minute: int
    retry_delays_s: list[int]
    column_map: Obj
    source: str
    paused_reason: str | None
    scheduled_for: str | None
    created_at: str
    updated_at: str
    started_at: str | None
    finished_at: str | None
    schedule: Obj | None
    progress: Obj | None  # solo en get


@dataclass
class CallsCampaignPage(Model):
    campaigns: list[CallsCampaign]
    next_cursor: str | None

    _nested = {"campaigns": (CallsCampaign, True)}


@dataclass
class CallsCampaignProgress(Model):
    orders: Obj
    outcomes: Obj
    calls: Obj


@dataclass
class CallsOrderResult(Model):
    external_id: str
    order_id: str | None
    result: str  # created | duplicate | corrected | invalid_phone | suppressed
    status: str | None
    reason: str | None


@dataclass
class CallsOrderSummary(Model):
    created: int
    duplicate: int
    corrected: int
    invalid_phone: int
    suppressed: int


@dataclass
class CallsCreateOrdersResult(Model):
    results: list[CallsOrderResult]
    summary: CallsOrderSummary
    replayed: bool
    # Del SDK:
    idempotency_key: str | None

    _nested = {
        "results": (CallsOrderResult, True),
        "summary": (CallsOrderSummary, False),
    }


@dataclass
class CallsOrder(Model):
    id: str
    external_id: str
    phone_masked: str
    status: str
    status_reason: str | None
    attempts_done: int
    next_attempt_at: str | None
    result_outcome: str | None
    last_call_id: str | None
    created_at: str
    updated_at: str


@dataclass
class CallsOrderDetail(CallsOrder):
    tech_retries: int
    max_attempts: int
    attempts_made: int
    attempts_exhausted: bool
    campaign_id: str
    import_batch_id: str | None
    attempts: list[Obj]
    callback: Obj | None
    # Con calls:transcripts.read:
    variables: Any
    notes: Any


@dataclass
class CallsOrderPage(Model):
    orders: list[CallsOrder]
    next_cursor: str | None

    _nested = {"orders": (CallsOrder, True)}


@dataclass
class CallsImport(Model):
    id: str
    campaign_id: str
    status: str  # queued | processing | done | failed
    file_name: str
    size_bytes: int
    mapping: Obj | None
    total_rows: int
    created_rows: int
    duplicate_rows: int
    invalid_phone_rows: int
    suppressed_rows: int
    rejected_rows: int
    error: str | None
    created_at: str
    started_at: str | None
    finished_at: str | None
    data_declared_at: str | None
    data_declaration_version: str | None


@dataclass
class CallsCallback(Model):
    id: str
    phone_masked: str
    scheduled_at: str
    local: str
    local_date: str
    local_time: str
    spoken: str
    timezone: str
    timezone_certain: bool
    zone_name: str
    status: str
    status_reason: str | None
    seq: int
    created_by: Any
    purpose: str
    attempts_done: int
    max_retries: int
    technical: bool
    agent_name: str
    origin_call_id: str | None
    dialed_call_id: str | None
    campaign_id: str | None
    campaign_name: str | None
    order_id: str | None
    order_ref: str | None
    created_at: str
    updated_at: str
    can_reschedule: bool
    can_cancel: bool
    waiting_reason: str | None
    next_open_at: str | None
    next_open_spoken: str | None
    note: str | None  # con calls:transcripts.read


@dataclass
class CallsCallbackPage(Model):
    items: list[CallsCallback]
    next_cursor: str | None
    technical_hold: Any

    _nested = {"items": (CallsCallback, True)}


@dataclass
class CallsPendingBySchedule(Model):
    now: str
    timezone: str
    total: int
    groups: list[Obj]


@dataclass
class CallsNote(Model):
    id: str
    call_id: str
    reason: str
    stops_retries: bool
    note: str
    flagged: bool
    alt_phone: str | None
    phone_masked: str
    status: str
    created_by: Any
    resolved_at: str | None
    resolved_by_role: str | None
    resolution_comment: str | None
    agent_name: str
    campaign_id: str | None
    campaign_name: str | None
    order_id: str | None
    order_ref: str | None
    created_at: str
    updated_at: str
    can_close: bool
    informational: bool


@dataclass
class CallsNotePage(Model):
    items: list[CallsNote]
    next_cursor: str | None
    pending_count: int

    _nested = {"items": (CallsNote, True)}
