from dataclasses import dataclass
from datetime import datetime, time, timedelta
from typing import List, Optional
from src.sncf import TrainDeparture
from src.gtfs import NextDeparture

@dataclass
class CascadeResult:
    train: TrainDeparture
    catches_connection: bool
    connection: Optional[NextDeparture]
    missed_count: int
    arrival_time: time

@dataclass
class DepartureAdvice:
    train: TrainDeparture
    leave_at: datetime
    message: str

class JourneyEngine:
    def __init__(self, transfer_margin_minutes: int = 10):
        self.margin = transfer_margin_minutes

    def cascade(
        self,
        train: TrainDeparture,
        connections: List[NextDeparture],
        arrival_offset_minutes: int = 5
    ) -> CascadeResult:
        arrival_dt = train.actual_time + timedelta(minutes=arrival_offset_minutes)
        arrival_t = arrival_dt.time()
        earliest_catchable = _add_minutes(arrival_t, self.margin)

        missed = 0
        caught = None
        for conn in sorted(connections, key=lambda c: c.departure_time):
            if conn.departure_time >= earliest_catchable:
                caught = conn
                break
            missed += 1

        return CascadeResult(
            train=train,
            catches_connection=caught is not None,
            connection=caught,
            missed_count=missed,
            arrival_time=arrival_t
        )

    def departure_advice(
        self,
        home_to_station_minutes: int,
        train: TrainDeparture,
        buffer_minutes: int = 0
    ) -> DepartureAdvice:
        leave_dt = train.actual_time - timedelta(
            minutes=home_to_station_minutes + buffer_minutes
        )
        if train.delay_minutes > 0:
            msg = (f"Ton train a {train.delay_minutes} min de retard. "
                   f"Tu peux partir a {leave_dt.strftime('%H:%M')}.")
        else:
            msg = f"Ton train est a l'heure. Pars a {leave_dt.strftime('%H:%M')}."
        return DepartureAdvice(train=train, leave_at=leave_dt, message=msg)

def _add_minutes(t: time, minutes: int) -> time:
    dt = datetime(2000, 1, 1, t.hour, t.minute, t.second) + timedelta(minutes=minutes)
    return dt.time()
