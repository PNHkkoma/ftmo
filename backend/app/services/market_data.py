from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import MarketBar
from app.domain.instruments import get_instrument
from app.domain.schemas import BarBatch


def _utc(value: datetime) -> datetime:
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)


def ingest_bars(db: Session, batch: BarBatch, *, commit: bool = True) -> int:
    symbol = get_instrument(batch.symbol).symbol
    duration = timedelta(minutes={"M15": 15, "H1": 60, "H4": 240}[batch.timeframe])
    now = datetime.now(timezone.utc)
    if any(_utc(bar.time) + duration > now for bar in batch.bars):
        raise ValueError(f"UNCLOSED_OR_FUTURE_{batch.timeframe}_BAR")
    times = [bar.time for bar in batch.bars]
    existing = {
        _utc(value)
        for value in db.scalars(
            select(MarketBar.open_time_utc).where(
                MarketBar.symbol == symbol,
                MarketBar.timeframe == batch.timeframe,
                MarketBar.open_time_utc.in_(times),
            )
        ).all()
    }
    inserted = 0
    for bar in batch.bars:
        if _utc(bar.time) in existing:
            continue
        db.add(
            MarketBar(
                symbol=symbol,
                timeframe=batch.timeframe,
                open_time_utc=bar.time,
                open=bar.open,
                high=bar.high,
                low=bar.low,
                close=bar.close,
                tick_volume=bar.tick_volume,
                spread=batch.spread,
                source=batch.source,
                ingested_at=datetime.now(timezone.utc),
            )
        )
        inserted += 1
        existing.add(_utc(bar.time))
    if commit:
        db.commit()
    return inserted


def ingest_signal_bars(db: Session, request) -> int:
    total = 0
    for timeframe, bars in (("M15", request.bars_m15), ("H1", request.bars_h1), ("H4", request.bars_h4)):
        if not bars:
            continue
        total += ingest_bars(
            db,
            BarBatch(symbol=request.market.symbol, timeframe=timeframe, spread=request.market.spread_pips, bars=bars),
            commit=False,
        )
    return total
