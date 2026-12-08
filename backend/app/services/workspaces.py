from collections import deque
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from secrets import token_urlsafe
from time import monotonic

from app.schemas.inventory import PlanResult, SimulationResult
from app.schemas.workspace import Operations, SalesRow, Summary
from app.services.sales import describe

TTL = 3600
MAX_WORKSPACES = 64
MAX_SESSION_WORKSPACES = 3
MAX_STORED_ROWS = 200_000


@dataclass(frozen=True)
class Workspace:
    owner: str
    expires: float
    summary: Summary
    rows: dict[tuple[str, str], list[SalesRow]]
    operations: dict[tuple[str, str], Operations]
    runs: dict[str, PlanResult | SimulationResult] = field(default_factory=dict)
    run_attempts: deque[float] = field(default_factory=deque)


class WorkspaceStore:
    def __init__(self, clock=monotonic):
        self.clock = clock
        self.entries: dict[str, Workspace] = {}

    def prune(self):
        now = self.clock()
        for key, item in tuple(self.entries.items()):
            if item.expires <= now:
                del self.entries[key]

    def get(self, key: str, owner: str | None) -> Workspace | None:
        self.prune()
        item = self.entries.get(key)
        return item if item and item.owner == owner else None

    def create(self, owner: str, rows: dict, operations: dict, currency: str | None,
               input_hash: str, seed: int | None, replace: str | None = None) -> Workspace:
        self.prune()
        old = self.get(replace, owner) if replace else None
        active = [item for item in self.entries.values() if item is not old]
        row_count = sum(map(len, rows.values()))
        if (len(active) >= MAX_WORKSPACES or
            sum(item.owner == owner for item in active) >= MAX_SESSION_WORKSPACES or
            sum(item.summary.row_count for item in active) + row_count > MAX_STORED_ROWS):
            raise OverflowError("Workspace capacity reached. Reset a workspace or try again later.")
        key = token_urlsafe(24)
        created = datetime.now(timezone.utc)
        series = [describe(items) for items in rows.values()]
        demo = seed is not None
        summary = Summary(
            id=key, source="Synthetic demo" if demo else "Uploaded sales",
            sales_provenance="simulated" if demo else "observed sales",
            operations_provenance="simulated" if demo else "user-entered" if operations else "not supplied",
            created_at=created.isoformat(), expires_at=(created + timedelta(seconds=TTL)).isoformat(),
            input_hash=input_hash, seed=seed, currency=currency, row_count=row_count,
            sku_count=len({key[0] for key in rows}), location_count=len({key[1] for key in rows}),
            start_date=min(item.start_date for item in series), end_date=max(item.end_date for item in series),
            missing_dates=sum(item.missing_dates for item in series), operations_count=len(operations), series=series,
        )
        item = Workspace(owner, self.clock() + TTL, summary, rows, operations)
        if old:
            del self.entries[old.summary.id]
        self.entries[key] = item
        return item
