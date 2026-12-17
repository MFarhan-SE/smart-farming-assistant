"""Scores crops against the season and the forecast, and recommends one."""
from crops import Crop, SEASONS, Wheat, Rice, Sugarcane, DEFAULT_CSV_PATH, load_crops_from_csv
from exception import InvalidInputError
from weather import Weather


class CropRecommender:
    def __init__(self, crops):
        self.__crops: list[Crop] = list(crops)          # aggregation

    @property
    def crops(self):
        return list(self.__crops)

    def load_crops_from_csv(self, path=DEFAULT_CSV_PATH):
        """Replace the crop list with the crops of the CSV file and return it."""
        self.__crops = load_crops_from_csv(path)
        return list(self.__crops)

    def score_crop(self, crop, weather):
        """Score 0-100 from season match, expected rain and temperature."""
        if not weather:
            return 0.0
        avg_rain = sum(w.rain_mm for w in weather) / len(weather)
        avg_temp = sum(w.temp_c for w in weather) / len(weather)
        score = 50.0 if crop.season == "Rabi" and avg_temp < 25 else 0.0
        score += 50.0 if crop.season == "Kharif" and avg_temp >= 25 else 0.0
        if isinstance(crop, Wheat) and crop.check_frost_risk(min(w.temp_c for w in weather)):
            score -= 20
        if isinstance(crop, (Rice, Sugarcane)):
            score += min(avg_rain * 5, 30)           # thirsty crops like rain
        else:
            score += max(30 - avg_rain * 5, 0)       # others prefer drier weather
        return max(min(score, 100.0), 0.0)

    def recommend(self, season, weather):
        """The best crop of the given season (Rabi or Kharif) for this forecast."""
        season = str(season).strip().title()
        if season not in SEASONS:
            raise InvalidInputError("Season must be 'Rabi' or 'Kharif'.")
        if not weather:
            raise InvalidInputError("A weather forecast is needed to recommend a crop.")
        candidates = [c for c in self.__crops if c.season == season]
        if not candidates:
            raise InvalidInputError(f"No {season} crops available to recommend.")
        return max(candidates, key=lambda c: self.score_crop(c, weather))
