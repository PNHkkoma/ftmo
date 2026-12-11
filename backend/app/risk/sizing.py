from decimal import ROUND_DOWN, Decimal


def calculate_lot(
    equity: float,
    risk_pct: float,
    stop_distance: float,
    tick_size: float,
    tick_value: float,
    volume_min: float,
    volume_max: float,
    volume_step: float,
) -> float:
    values = (equity, risk_pct, stop_distance, tick_size, tick_value, volume_min, volume_max, volume_step)
    if any(value <= 0 for value in values):
        raise ValueError("All sizing inputs must be positive")
    risk_amount = equity * risk_pct / 100
    monetary_loss_per_lot = stop_distance / tick_size * tick_value
    raw = Decimal(str(risk_amount / monetary_loss_per_lot))
    step = Decimal(str(volume_step))
    rounded = (raw / step).to_integral_value(rounding=ROUND_DOWN) * step
    if rounded < Decimal(str(volume_min)):
        raise ValueError("Calculated volume is below broker minimum")
    return float(min(rounded, Decimal(str(volume_max))))
