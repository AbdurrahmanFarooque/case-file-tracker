from datetime import date

from pydantic import BaseModel


class CaseDetails(BaseModel):
    cnr: str
    case_type: str
    case_number: int
    case_year: int
    petitioner: str
    respondent: str
    filing_date: date
    status: str
