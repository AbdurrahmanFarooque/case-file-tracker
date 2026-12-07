from collections.abc import Sequence
from typing import Protocol

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.schemas.case import CaseDetails

_COLUMNS = (
    "cnr, case_type, case_number, case_year, "
    "petitioner, respondent, filing_date, status"
)


class CaseRepository(Protocol):
    """Read-only access to the court's case data. No write methods, by design."""

    async def get_by_cnr(self, cnr: str) -> CaseDetails | None: ...

    async def get_many(self, cnrs: Sequence[str]) -> dict[str, CaseDetails]: ...


class DemoCaseRepository:
    """Backed by the demo case_master table in our own database (dev only)."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_by_cnr(self, cnr: str) -> CaseDetails | None:
        result = await self._session.execute(
            text(f"select {_COLUMNS} from case_master where cnr = :cnr"),
            {"cnr": cnr},
        )
        row = result.mappings().first()
        return CaseDetails(**row) if row else None

    async def get_many(self, cnrs: Sequence[str]) -> dict[str, CaseDetails]:
        if not cnrs:
            return {}
        result = await self._session.execute(
            text(f"select {_COLUMNS} from case_master where cnr = any(:cnrs)"),
            {"cnrs": list(cnrs)},
        )
        return {row["cnr"]: CaseDetails(**row) for row in result.mappings()}
    