from abc import ABC, abstractmethod
from exception import InvalidInputError
import datetime as dt
LITRES_PER_MM_PER_ACRE = 4046.86

class Crop(ABC):
    """Abstract base class for all crops."""

    def __init__(self, name, season, growing_days):
        self.__name = ""
        self.name = name
        if season not in ("Rabi", "Kharif"):
            raise InvalidInputError("Season must be 'Rabi' or 'Kharif'.")
        self.__season = season
        if int(growing_days) <= 0:
            raise InvalidInputError("Growing days must be positive.")
        self.__growing_days = int(growing_days)
   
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

    @abstractmethod
    def calculate_water_need(self, area):
        """Total water need in litres for the given area (acres)."""
        pass

    def __str__(self):
        return f"{self.__name} ({self.__season}, {self.__growing_days} days)"



class Wheat(Crop):
    def __init__(self):
        super().__init__("Wheat", "Rabi", 150)
        self.__frost_limit_c = 2.0

    @property
    def frost_limit_c(self):
        return self.__frost_limit_c

    def check_frost_risk(self, temp_c):
        return temp_c <= self.__frost_limit_c

    def calculate_water_need(self, area):
        return 450 * LITRES_PER_MM_PER_ACRE * area      # about 450 mm per season

class Rice(Crop):
    def __init__(self):
        super().__init__("Rice", "Kharif", 120)
        self.__flood_depth_cm = 10.0

    @property
    def flood_depth_cm(self):
        return self.__flood_depth_cm

    def flood_irrigation(self, area):
        """Litres needed to flood the field to the standard depth."""
        return self.__flood_depth_cm * 10 * LITRES_PER_MM_PER_ACRE * area

    def calculate_water_need(self, area):
        return 1200 * LITRES_PER_MM_PER_ACRE * area     # about 1200 mm per season


class Cotton(Crop):
    def __init__(self):
        super().__init__("Cotton", "Kharif", 180)
        self.__spray_gap_days = 14

    @property
    def spray_gap_days(self):
        return self.__spray_gap_days

    def schedule_pest_spray(self):
        start = dt.date.today()
        return [start + dt.timedelta(days=d)
                for d in range(self.__spray_gap_days, self.growing_days, self.__spray_gap_days)]

    def calculate_water_need(self, area):
        return 700 * LITRES_PER_MM_PER_ACRE * area      # about 700 mm per season


class Sugarcane(Crop):
    def __init__(self):
        super().__init__("Sugarcane", "Kharif", 330)
        self.__cycle_months = 11

    @property
    def cycle_months(self):
        return self.__cycle_months

    def calculate_water_need(self, area):
        return 1800 * LITRES_PER_MM_PER_ACRE * area     # long cycle, very thirsty


CROP_CLASSES = {"Wheat": Wheat, "Rice": Rice, "Cotton": Cotton, "Sugarcane": Sugarcane}
    