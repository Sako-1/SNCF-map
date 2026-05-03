import pytest
from datetime import time, datetime, timedelta
from src.journey import JourneyEngine, CascadeResult, DepartureAdvice
from src.sncf import TrainDeparture
from src.gtfs import NextDeparture

def make_train(delay_minutes: int, hour: int = 17, minute: int = 30) -> TrainDeparture:
    base = datetime(2026, 5, 2, hour, minute)
    actual = base + timedelta(minutes=delay_minutes)
    return TrainDeparture(
        train_number="12345", direction="Tours",
        scheduled_time=base, actual_time=actual,
        delay_minutes=delay_minutes, line_name="TER"
    )

def make_connection(hour: int, minute: int) -> NextDeparture:
    return NextDeparture(
        stop_id="S1", stop_name="Gare de Tours",
        route_name="Tram A", departure_time=time(hour, minute)
    )

def test_no_delay_catches_first_connection():
    engine = JourneyEngine(transfer_margin_minutes=10)
    train = make_train(delay_minutes=0)
    connections = [make_connection(17, 45), make_connection(18, 15)]
    result = engine.cascade(train, connections, arrival_offset_minutes=5)
    assert result.catches_connection is True
    assert result.connection.departure_time == time(17, 45)

def test_big_delay_misses_first_connection():
    engine = JourneyEngine(transfer_margin_minutes=10)
    train = make_train(delay_minutes=30)
    connections = [make_connection(17, 45), make_connection(18, 20)]
    result = engine.cascade(train, connections, arrival_offset_minutes=5)
    assert result.catches_connection is True
    assert result.connection.departure_time == time(18, 20)
    assert result.missed_count == 1

def test_all_connections_missed():
    engine = JourneyEngine(transfer_margin_minutes=10)
    train = make_train(delay_minutes=60)
    connections = [make_connection(17, 45), make_connection(18, 15)]
    result = engine.cascade(train, connections, arrival_offset_minutes=5)
    assert result.catches_connection is False

def test_departure_advice_on_time():
    engine = JourneyEngine(transfer_margin_minutes=10)
    train = make_train(delay_minutes=0)
    advice = engine.departure_advice(home_to_station_minutes=25, train=train)
    assert advice.leave_at.hour == 17
    assert advice.leave_at.minute == 5

def test_departure_advice_with_delay():
    engine = JourneyEngine(transfer_margin_minutes=10)
    train = make_train(delay_minutes=20)
    advice = engine.departure_advice(home_to_station_minutes=25, train=train)
    assert advice.leave_at.hour == 17
    assert advice.leave_at.minute == 25
