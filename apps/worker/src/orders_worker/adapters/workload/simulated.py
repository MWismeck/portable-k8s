import asyncio
from uuid import UUID


class SimulatedWorkload:
    def __init__(self, duration_seconds: float) -> None:
        self._duration = duration_seconds

    async def perform(self, order_id: UUID) -> None:
        await asyncio.sleep(self._duration)
