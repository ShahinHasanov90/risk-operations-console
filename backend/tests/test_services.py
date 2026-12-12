from datetime import date

from sqlalchemy.ext.asyncio import AsyncSession

from app.services import analytics_service as svc


async def test_moving_average_uses_trailing_window(session: AsyncSession, seeded: dict) -> None:
    # The query looks back 2 * window_days, so window 4 covers all 8 seeded days.
    rows = await svc.compute_moving_average(session, window_days=4, end_date=date(2026, 1, 8))
    assert [r["daily_count"] for r in rows] == [1] * 8
    # Day 1 averages only itself, day 3 averages days 1..3, day 8 averages days 5..8.
    assert rows[0]["moving_avg_value"] == 1000.0
    assert rows[2]["moving_avg_value"] == 2000.0
    assert rows[7]["moving_avg_value"] == 6500.0


async def test_moving_average_filters_hs_prefix(session: AsyncSession, seeded: dict) -> None:
    rows = await svc.compute_moving_average(
        session, window_days=30, end_date=date(2026, 1, 8), hs_code_prefix="6204"
    )
    assert [r["date"] for r in rows] == ["2026-01-07", "2026-01-08"]


async def test_risk_percentiles(session: AsyncSession, seeded: dict) -> None:
    out = await svc.compute_risk_percentiles(session, [0.5, 0.99])
    # Scores are 10..80; nearest-rank-below on 8 values.
    assert out == {"p50": 40.0, "p99": 70.0}


async def test_risk_percentiles_empty_table(session: AsyncSession) -> None:
    assert await svc.compute_risk_percentiles(session) == {
        "p50": 0.0,
        "p90": 0.0,
        "p95": 0.0,
        "p99": 0.0,
    }


async def test_corridor_summary_groups_by_route(session: AsyncSession, seeded: dict) -> None:
    rows = await svc.get_corridor_summary(session)
    by_route = {(r["origin"], r["destination"]): r for r in rows}
    assert set(by_route) == {("TR", "AZ"), ("CN", "AZ")}
    cn = by_route[("CN", "AZ")]
    assert cn["declaration_count"] == 4
    assert cn["total_value"] == 2000 + 4000 + 6000 + 8000
    assert cn["flagged_count"] == 1
    assert by_route[("TR", "AZ")]["flagged_count"] == 0
    # Highest total value first.
    assert rows[0]["origin"] == "CN"
