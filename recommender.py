from crops import Crop,Wheat,Rice,Sugarcane
from models import Weather
from exception import InvalidInputError

class CropRecommender:
    def __init__(self, crops: list[Crop]):
        self.__crops = list(crops)          # aggregation

    @property
    def crops(self):
        return list(self.__crops)

    def score_crop(self, crop: Crop, weather: list[Weather]):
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

    def recommend(self, season, weather: list[Weather]):
        candidates = [c for c in self.__crops if c.season == season] or self.__crops
        if not candidates:
            raise InvalidInputError("No crops available to recommend.")
        return max(candidates, key=lambda c: self.score_crop(c, weather))