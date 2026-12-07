import asyncio
import random
from datetime import date, timedelta

from sqlalchemy import text

from app.core.cnr import is_valid_cnr
from app.db import engine

COURT_CODE = "DLHC01"  # made-up test value
CASE_TYPES = ["WP(C)", "CRL.A.", "FAO", "CS(OS)", "RFA", "W.P.(CRL)"]
FIRST = ["Asha", "Ravi", "Meena", "Imran", "Kavita", "Suresh", "Farah", "Anil"]
LAST = ["Sharma", "Verma", "Khan", "Gupta", "Nair", "Singh", "Iyer", "Das"]
STATUSES = ["Pending", "Pending", "Pending", "Disposed"]

CREATE_SQL = """
CREATE TABLE IF NOT EXISTS case_master (
    cnr          text PRIMARY KEY,
    case_type    text NOT NULL,
    case_number  integer NOT NULL,
    case_year    integer NOT NULL,
    petitioner   text NOT NULL,
    respondent   text NOT NULL,
    filing_date  date NOT NULL,
    status       text NOT NULL
)
"""

INSERT_SQL = """
INSERT INTO case_master
    (cnr, case_type, case_number, case_year, petitioner, respondent, filing_date, status)
VALUES
    (:cnr, :case_type, :case_number, :case_year, :petitioner, :respondent, :filing_date, :status)
ON CONFLICT (cnr) DO NOTHING
"""


def build_rows(count: int) -> list[dict]:
    rng = random.Random(42)  # fixed seed: same data every run
    rows = []
    for i in range(1, count + 1):
        year = rng.randint(2018, 2026)
        serial = i
        cnr = f"{COURT_CODE}{serial:06d}{year}"
        assert is_valid_cnr(cnr), cnr
        rows.append(
            {
                "cnr": cnr,
                "case_type": rng.choice(CASE_TYPES),
                "case_number": serial,
                "case_year": year,
                "petitioner": f"{rng.choice(FIRST)} {rng.choice(LAST)}",
                "respondent": f"{rng.choice(FIRST)} {rng.choice(LAST)}",
                "filing_date": date(year, 1, 1) + timedelta(days=rng.randint(0, 330)),
                "status": rng.choice(STATUSES),
            }
        )
    return rows


async def main(count: int = 500) -> None:
    async with engine.begin() as conn:
        await conn.execute(text(CREATE_SQL))
        await conn.execute(text(INSERT_SQL), build_rows(count))
        total = (await conn.execute(text("select count(*) from case_master"))).scalar()
    print(f"case_master now has {total} rows")
    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())