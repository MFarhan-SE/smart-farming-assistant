"""Crop classes (abstract Crop + Wheat, Rice, Cotton, Sugarcane).

Crop requirements are not hard-coded: every crop is built from one row
(a dict) of data/crops.csv, so ``Crop(csv_row)`` as in the UML diagram.
"""
from abc import ABC, abstractmethod
import csv
import datetime as dt
from pathlib import Path

from exception import InvalidInputError

LITRES_PER_MM_PER_ACRE = 4046.86
DEFAULT_CSV_PATH = Path(__file__).resolve().parent / "data" / "crops.csv"
SEASONS = ("Rabi", "Kharif")


def _text(row, key):
    value = str(row.get(key) or "").strip()
    if not value:
        raise InvalidInputError(f"Crop data is missing '{key}'.")
    return value


def _number(row, key):
    try:
        return float(row[key])
    except (KeyError, TypeError, ValueError):
        raise InvalidInputError(f"Crop data has a missing or invalid number for '{key}'.")


def _positive(value, label):
    if value <= 0:
        raise InvalidInputError(f"{label} must be greater than zero.")
    return value


class Crop(ABC):
    """Abstract base class for all crops.

    csv_row keys: name, season, growing_days, water_need (mm per season),
    fertilizer_need (kg per acre), average_yield (kg per acre).
    """

    def __init__(self, csv_row):
        self.__name = ""
        self.__water_need = 0.0
        self.name = _text(csv_row, "name")
        season = _text(csv_row, "season").title()
        if season not in SEASONS:
            raise InvalidInputError("Season must be 'Rabi' or 'Kharif'.")
        self.__season = season
        self.__growing_days = int(_positive(_number(csv_row, "growing_days"), "Growing days"))
        self.water_need = _number(csv_row, "water_need")
        self.__fertilizer_need = _positive(_number(csv_row, "fertilizer_need"), "Fertilizer need")
        self.__average_yield = _positive(_number(csv_row, "average_yield"), "Average yield")

    @property
    def name(self):
        return self.__name

    @name.setter
    def name(self, name):
        if not isinstance(name, str) or not name.strip():
            raise InvalidInputError("Crop name cannot be empty.")
        self.__name = name.strip()

    @property
    def season(self):
        return self.__season

    @property
    def growing_days(self):
        return self.__growing_days

    @property
    def water_need(self):
        """Water need in mm per season."""
        return self.__water_need

    @water_need.setter
    def water_need(self, value):
        self.__water_need = _positive(float(value), "Water need")

    @property
    def fertilizer_need(self):
        return self.__fertilizer_need

    @property
    def average_yield(self):
        return self.__average_yield

    def _litres_for(self, area):
        """Shared helper: litres needed for `area` acres at this crop's water need."""
        return self.__water_need * LITRES_PER_MM_PER_ACRE * _positive(float(area), "Area")

    @abstractmethod
    def calculate_water_need(self, area):
        """Total water need in litres for the given area (acres)."""

    def __str__(self):
        return f"{self.__name} ({self.__season}, {self.__growing_days} days)"


class Wheat(Crop):
    def __init__(self, csv_row, frost_limit_c=None):
        super().__init__(csv_row)
        limit = _number(csv_row, "frost_limit_c") if frost_limit_c is None else frost_limit_c
        self.__frost_limit_c = float(limit)

    @property
    def frost_limit_c(self):
        return self.__frost_limit_c

    def check_frost_risk(self, temp_c):
        """True if the temperature is at or below the crop's frost limit."""
        return temp_c <= self.__frost_limit_c

    def calculate_water_need(self, area):
        return self._litres_for(area)


class Rice(Crop):
    def __init__(self, csv_row, flood_depth_cm=None):
        super().__init__(csv_row)
        depth = _number(csv_row, "flood_depth_cm") if flood_depth_cm is None else flood_depth_cm
        self.__flood_depth_cm = _positive(float(depth), "Flood depth")

    @property
    def flood_depth_cm(self):
        return self.__flood_depth_cm

    def flood_irrigation(self, area):
        """Litres needed to flood the field once to the standard depth."""
        depth_mm = self.__flood_depth_cm * 10
        return depth_mm * LITRES_PER_MM_PER_ACRE * _positive(float(area), "Area")

    def calculate_water_need(self, area):
        return self._litres_for(area)


class Cotton(Crop):
    def __init__(self, csv_row, spray_gap_days=None):
        super().__init__(csv_row)
        gap = _number(csv_row, "spray_gap_days") if spray_gap_days is None else spray_gap_days
        self.__spray_gap_days = int(_positive(float(gap), "Spray gap"))

    @property
    def spray_gap_days(self):
        return self.__spray_gap_days

    def schedule_pest_spray(self, start=None):
        """Spray dates, one every `spray_gap_days`, from `start` (default today)."""
        start = start or dt.date.today()
        return [start + dt.timedelta(days=d)
                for d in range(self.__spray_gap_days, self.growing_days, self.__spray_gap_days)]

    def calculate_water_need(self, area):
        return self._litres_for(area)


class Sugarcane(Crop):
    def __init__(self, csv_row, cycle_months=None):
        super().__init__(csv_row)
        months = _number(csv_row, "cycle_months") if cycle_months is None else cycle_months
        self.__cycle_months = int(_positive(float(months), "Cycle months"))

    @property
    def cycle_months(self):
        return self.__cycle_months

    def calculate_water_need(self, area):
        return self._litres_for(area)


CROP_CLASSES = {"Wheat": Wheat, "Rice": Rice, "Cotton": Cotton, "Sugarcane": Sugarcane}


def crop_from_row(row):
    """Build the right Crop subclass from one data row (CSV or database)."""
    name = str(row.get("name") or "").strip().title()
    if name not in CROP_CLASSES:
        raise InvalidInputError(f"Unknown crop '{name}'.")
    return CROP_CLASSES[name](row)


def load_crops_from_csv(path=DEFAULT_CSV_PATH):
    """Read the crop requirements file and return one Crop object per row."""
    try:
        with open(path, newline="", encoding="utf-8") as f:
            crops = [crop_from_row(row) for row in csv.DictReader(f)]
    except OSError as exc:
        raise InvalidInputError(f"Cannot read crop data file: {exc}")
    if not crops:
        raise InvalidInputError("The crop data file has no crops.")
    return crops


def create_crop(name, path=DEFAULT_CSV_PATH):
    """A new Crop object for `name` (e.g. 'wheat'), built from the CSV data."""
    wanted = str(name).strip().title()
    for crop in load_crops_from_csv(path):
        if crop.name == wanted:
            return crop
    raise InvalidInputError(f"Unknown crop '{name}'. Available: {', '.join(CROP_CLASSES)}")
