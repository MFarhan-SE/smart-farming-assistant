import datetime as dt

import pytest
import requests

from exception import InvalidInputError, WeatherAPIError
from irrigation import IrrigationSchedule
from field import Field
from recommender import CropRecommender
from crops import create_crop, load_crops_from_csv
from weather import Weather

TODAY = dt.date(2026, 12, 15)


class FakeResponse:
    def __init__(self, data=None, error=None):
        self.data, self.error = data, error

    def raise_for_status(self):
        if self.error:
            raise self.error

    def json(self):
        return self.data


GOOD = {"daily": {"time": ["2026-12-16", "2026-12-17", "2026-12-18"],
                  "precipitation_sum": [0.0, None, 4.0],
                  "temperature_2m_mean": [14.2, 13.1, None]}}


# ---- Weather ------------------------------------------------------------------
def test_weather_basics():
    w = Weather(TODAY, 3.0, 12)
    assert (w.date, w.rain_mm, w.temp_c, w.will_rain()) == (TODAY, 3.0, 12.0, True)
    assert Weather(TODAY, 1.9, 12).will_rain() is False


def test_weather_validation():
    for args in [("x", 1, 1), (TODAY, -1, 1), (TODAY, "a", 1)]:
        with pytest.raises(InvalidInputError):
            Weather(*args)


def test_fetch_forecast_parses_the_api_answer(monkeypatch):
    seen = {}

    def fake_get(url, params=None, timeout=None):
        seen.update(url=url, params=params)
        return FakeResponse(GOOD)

    monkeypatch.setattr(requests, "get", fake_get)
    days = Weather.fetch_forecast(31.52, 74.36)
    assert len(days) == 2                       # the day without a temperature is skipped
    assert days[1].rain_mm == 0 and days[0].temp_c == 14.2
    assert seen["params"]["latitude"] == 31.52 and "open-meteo" in seen["url"]


@pytest.mark.parametrize("response", [
    FakeResponse(error=requests.HTTPError("500")), FakeResponse({"oops": 1})])
def test_fetch_forecast_errors_become_weather_api_error(monkeypatch, response):
    monkeypatch.setattr(requests, "get", lambda *a, **k: response)
    with pytest.raises(WeatherAPIError):
        Weather.fetch_forecast(31, 74)


def test_fetch_forecast_network_down(monkeypatch):
    def boom(*a, **k):
        raise requests.ConnectionError("no internet")

    monkeypatch.setattr(requests, "get", boom)
    with pytest.raises(WeatherAPIError):
        Weather.fetch_forecast(31, 74)


def test_fetch_forecast_bad_location():
    for lat, lon in [(100, 0), (0, 200), ("a", 1)]:
        with pytest.raises(WeatherAPIError):
            Weather.fetch_forecast(lat, lon)


def test_load_from_csv(tmp_path):
    from menu import SAMPLE_WEATHER_CSV
    days = Weather.load_from_csv(SAMPLE_WEATHER_CSV)
    assert len(days) == 7 and days[2].will_rain()
    with pytest.raises(WeatherAPIError):
        Weather.load_from_csv(tmp_path / "missing.csv")
    bad = tmp_path / "bad.csv"
    bad.write_text("date,rain_mm,temp_c\nnot-a-date,1,2\n")
    with pytest.raises(WeatherAPIError):
        Weather.load_from_csv(bad)


# ---- IrrigationSchedule ---------------------------------------------------------
def test_schedule_skips_rainy_days(forecast, wheat):
    field = Field(1, 2, "loam")
    schedule = IrrigationSchedule(field, wheat)
    entries = schedule.create_schedule(forecast)
    assert [e["action"] for e in entries].count("IRRIGATE") == 5
    assert entries[2]["action"].startswith("SKIP") and entries[2]["litres"] == 0.0
    expected = wheat.calculate_water_need(2) / (wheat.growing_days / 7)
    assert entries[0]["litres"] == pytest.approx(expected, abs=0.1)
    assert schedule.entries == entries


def test_schedule_needs_a_forecast(wheat):
    with pytest.raises(InvalidInputError):
        IrrigationSchedule(Field(1, 2, "loam"), wheat).create_schedule([])


def test_should_skip(wheat):
    schedule = IrrigationSchedule(Field(1, 2, "loam"), wheat)
    assert schedule.should_skip(Weather(TODAY, 5, 10)) is True
    assert schedule.should_skip(Weather(TODAY, 0, 10)) is False


# ---- CropRecommender -------------------------------------------------------------
def make_weather(rain, temp, days=5):
    return [Weather(TODAY + dt.timedelta(days=i), rain, t) for i, t in enumerate([temp] * days)]


def test_recommender_loads_csv():
    recommender = CropRecommender([])
    assert len(recommender.load_crops_from_csv()) == 4 and len(recommender.crops) == 4


def test_rabi_recommends_wheat():
    recommender = CropRecommender(load_crops_from_csv())
    assert recommender.recommend("rabi", make_weather(0, 12)).name == "Wheat"


def test_kharif_depends_on_rain():
    recommender = CropRecommender(load_crops_from_csv())
    assert recommender.recommend("Kharif", make_weather(6, 32)).name == "Rice"
    assert recommender.recommend("Kharif", make_weather(0, 32)).name == "Cotton"


def test_frost_lowers_the_wheat_score(wheat):
    recommender = CropRecommender([wheat])
    warm = [Weather(TODAY, 0, 6), Weather(TODAY, 0, 5)]
    frosty = [Weather(TODAY, 0, 1), Weather(TODAY, 0, 10)]
    assert recommender.score_crop(wheat, warm) - recommender.score_crop(wheat, frosty) == 20


def test_recommender_errors(wheat):
    recommender = CropRecommender([wheat])
    with pytest.raises(InvalidInputError):
        recommender.recommend("Summer", make_weather(0, 10))
    with pytest.raises(InvalidInputError):
        recommender.recommend("Rabi", [])
    with pytest.raises(InvalidInputError):
        recommender.recommend("Kharif", make_weather(0, 30))     # no Kharif crop in the list
    assert recommender.score_crop(wheat, []) == 0.0
