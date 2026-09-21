from dataclasses import dataclass
from uuid import UUID


@dataclass(frozen=True, slots=True)
class Actor:
    """Identity supplied by a trusted adapter, never from command payloads."""

    user_id: UUID
