from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_session
from app.repositories.case_repository import CaseRepository, DemoCaseRepository


def get_case_repository(session: AsyncSession = Depends(get_session)) -> CaseRepository:
    return DemoCaseRepository(session)
