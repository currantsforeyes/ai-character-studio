"""Worker event transport kept separate from HTTP route handlers."""

import asyncio
from contextlib import asynccontextmanager
from dataclasses import dataclass
from typing import AsyncIterator

from .schemas import JobStatus


@dataclass(frozen=True)
class WorkerEvent:
    job_id: str
    status: JobStatus
    progress: int
    message: str


class JobEventBroker:
    def __init__(self) -> None:
        self._subscribers: dict[str, set[asyncio.Queue[WorkerEvent]]] = {}

    async def publish(self, event: WorkerEvent) -> None:
        for queue in tuple(self._subscribers.get(event.job_id, ())):
            await queue.put(event)

    @asynccontextmanager
    async def subscribe(self, job_id: str) -> AsyncIterator[asyncio.Queue[WorkerEvent]]:
        queue: asyncio.Queue[WorkerEvent] = asyncio.Queue()
        self._subscribers.setdefault(job_id, set()).add(queue)
        try:
            yield queue
        finally:
            subscribers = self._subscribers.get(job_id)
            if subscribers is not None:
                subscribers.discard(queue)
                if not subscribers:
                    self._subscribers.pop(job_id, None)

