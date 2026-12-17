"""Daily weather (one object per day) and the Open-Meteo forecast download."""
import csv
import datetime as dt

from exception import InvalidInputError, WeatherAPIError

RAIN_THRESHOLD_MM = 2.0
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"


class Weather:
    def __init__(self, date, rain_mm, temp_c):
        if not isinstance(date, dt.date):
            raise InvalidInputError("Date must be a date object.")
        try:
            self.__rain_mm = float(rain_mm)
            self.__temp_c = float(temp_c)
        except (TypeError, ValueError):
            raise InvalidInputError("Rain and temperature must be numbers.")
        if self.__rain_mm < 0:
            raise InvalidInputError("Rain cannot be negative.")
        self.__date = date

    @property
    def date(self):
        return self.__date

    @property
    def rain_mm(self):
        return self.__rain_mm

    @property
    def temp_c(self):
        return self.__temp_c

    @staticmethod
    def fetch_forecast(lat, lon):
        """7-day forecast from the free Open-Meteo API (raises WeatherAPIError)."""
        try:
            lat, lon = float(lat), float(lon)
        except (TypeError, ValueError):
            raise WeatherAPIError("Latitude and longitude must be numbers.")
        if not (-90 <= lat <= 90 and -180 <= lon <= 180):
            raise WeatherAPIError("Latitude or longitude is out of range.")
        try:
            import requests
        except ImportError:
            raise WeatherAPIError("The 'requests' package is not installed.")
        params = {"latitude": lat, "longitude": lon,
                  "daily": "temperature_2m_mean,precipitation_sum",
                  "timezone": "auto"}
        try:
            resp = requests.get(FORECAST_URL, params=params, timeout=10)
            resp.raise_for_status()
            daily = resp.json()["daily"]
            days = zip(daily["time"], daily["precipitation_sum"], daily["temperature_2m_mean"])
            return [Weather(dt.date.fromisoformat(d), rain or 0, temp)
                    for d, rain, temp in days if temp is not None]
        except (requests.RequestException, KeyError, TypeError, ValueError, InvalidInputError) as exc:
            raise WeatherAPIError(f"Could not fetch forecast: {exc}")

    @staticmethod
    def load_from_csv(path):
        """Offline fallback. CSV columns: date,rain_mm,temp_c"""
        try:
            with open(path, newline="", encoding="utf-8") as f:
                return [Weather(dt.date.fromisoformat(r["date"]), r["rain_mm"], r["temp_c"])
                        for r in csv.DictReader(f)]
        except (OSError, KeyError, ValueError, InvalidInputError) as exc:
            raise WeatherAPIError(f"Could not read weather CSV: {exc}")

    def will_rain(self):
        """True when enough rain is expected that irrigation can be skipped."""
        return self.__rain_mm >= RAIN_THRESHOLD_MM
