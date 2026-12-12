import uuid
from datetime import date

import httpx

from app.main import app


def _payload(importer_id: uuid.UUID, **overrides: object) -> dict:
    body = {
        "declaration_number": "AZ-2026-99999",
        "declaration_date": date(2026, 2, 1).isoformat(),
        "direction": "import",
        "origin_country": "TR",
        "destination_country": "AZ",
        "hs_code": "8471300000",
        "quantity": "5",
        "declared_value": "1500.00",
        "weight_kg": 12.5,
        "importer_id": str(importer_id),
    }
    body.update(overrides)
    return body


async def test_app_imports_and_lifespan_runs() -> None:
    async with app.router.lifespan_context(app):
        pass


async def test_health(client: httpx.AsyncClient) -> None:
    r = await client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "healthy"


async def test_create_and_fetch_declaration(client: httpx.AsyncClient, seeded: dict) -> None:
    imp = seeded["importers"][0]
    r = await client.post("/api/v1/trades", json=_payload(imp.id))
    assert r.status_code == 201, r.text
    created = r.json()
    assert created["is_flagged"] is False

    r = await client.get(f"/api/v1/trades/{created['id']}")
    assert r.status_code == 200, r.text
    assert r.json()["importer"]["tax_id"] == imp.tax_id


async def test_create_declaration_unknown_importer_is_404(client: httpx.AsyncClient) -> None:
    r = await client.post("/api/v1/trades", json=_payload(uuid.uuid4()))
    assert r.status_code == 404


async def test_create_declaration_rejects_bad_direction(
    client: httpx.AsyncClient, seeded: dict
) -> None:
    r = await client.post(
        "/api/v1/trades", json=_payload(seeded["importers"][0].id, direction="transit")
    )
    assert r.status_code == 422


async def test_list_declarations_paginates(client: httpx.AsyncClient, seeded: dict) -> None:
    r = await client.get("/api/v1/trades", params={"page": 1, "page_size": 5})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["total"] == 8
    assert len(body["items"]) == 5


async def test_risk_score_out_of_range_is_rejected(
    client: httpx.AsyncClient, seeded: dict
) -> None:
    decl = seeded["declarations"][0]
    r = await client.post(
        "/api/v1/risk/scores",
        json={
            "declaration_id": str(decl.id),
            "score": 101,
            "risk_category": "valuation",
            "rule_code": "R-X",
        },
    )
    assert r.status_code == 422
