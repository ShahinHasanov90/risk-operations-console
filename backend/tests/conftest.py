"""Shared fixtures: a throwaway SQLite database and an ASGI test client.

The settings object is cached, so DATABASE_URL must be set before any
``app`` module is imported.
"""

import os
import tempfile
import uuid
from collections.abc import AsyncIterator
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

_DB_DIR = tempfile.mkdtemp(prefix="roc-tests-")
os.environ["DATABASE_URL"] = f"sqlite+aiosqlite:///{Path(_DB_DIR) / 'test.db'}"
os.environ.setdefault("REDIS_URL", "redis://localhost:6379/15")

import httpx  # noqa: E402
import pytest  # noqa: E402
from sqlalchemy.ext.asyncio import AsyncSession  # noqa: E402

from app.db import async_session, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Base  # noqa: E402
from app.models.trade import Importer, RiskScore, TradeDeclaration  # noqa: E402


@pytest.fixture(autouse=True)
async def _schema() -> AsyncIterator[None]:
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
    yield


@pytest.fixture
async def session() -> AsyncIterator[AsyncSession]:
    async with async_session() as s:
        yield s


@pytest.fixture
async def client() -> AsyncIterator[httpx.AsyncClient]:
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
        yield c


@pytest.fixture
async def seeded(session: AsyncSession) -> dict:
    """Two importers, eight declarations over eight days, one risk score each."""
    imp_a = Importer(name="Caspian Trade LLC", tax_id="1000000001", country_code="AZ")
    imp_b = Importer(name="Anatolia Export AS", tax_id="2000000002", country_code="TR")
    session.add_all([imp_a, imp_b])
    await session.flush()

    start = date(2026, 1, 1)
    decls = []
    for i in range(8):
        d = TradeDeclaration(
            id=uuid.uuid4(),
            declaration_number=f"AZ-2026-{i:05d}",
            importer_id=(imp_a if i % 2 == 0 else imp_b).id,
            declaration_date=start + timedelta(days=i),
            direction="import",
            origin_country="TR" if i % 2 == 0 else "CN",
            destination_country="AZ",
            hs_code="8471300000" if i < 6 else "6204420000",
            quantity=Decimal("10"),
            declared_value=Decimal(str(1000 * (i + 1))),
            weight_kg=100.0 + i,
            is_flagged=(i == 7),
        )
        decls.append(d)
    session.add_all(decls)
    await session.flush()
    for i, d in enumerate(decls):
        session.add(
            RiskScore(
                declaration_id=d.id,
                score=float(10 * (i + 1)),
                risk_category="valuation",
                rule_code=f"R{i}",
                severity="low" if i < 4 else "high",
            )
        )
    await session.commit()
    return {"importers": [imp_a, imp_b], "declarations": decls, "start": start}
