"""Smart irrigation plan: water the crop weekly, but skip days with rain."""
from exception import InvalidInputError


class IrrigationSchedule:
    def __init__(self, field, crop):
        self.__field = field
        self.__crop = crop
        self.__entries: list[dict] = []

    @property
    def entries(self):
        return list(self.__entries)

    def should_skip(self, weather):
        """True when the forecast day has enough rain to skip irrigating."""
        return weather.will_rain()

    def create_schedule(self, forecast):
        """One entry per forecast day: IRRIGATE, or SKIP when rain is expected."""
        if not forecast:
            raise InvalidInputError("A forecast is needed to create a schedule.")
        total = self.__crop.calculate_water_need(self.__field.area)
        irrigations = max(self.__crop.growing_days / 7, 1)        # about once a week
        per_irrigation = total / irrigations
        self.__entries = []
        for day in forecast:
            skip = self.should_skip(day)
            self.__entries.append({
                "date": day.date,
                "action": "SKIP (rain expected)" if skip else "IRRIGATE",
                "litres": 0.0 if skip else round(per_irrigation, 1),
            })
        return list(self.__entries)
