"""A field owned by a farmer (composition) holding crops, costs and harvests."""
from crops import Crop
from exception import InvalidInputError
from expenses import Expense
from fertilizer import Fertilizer
from harvest import HarvestRecord


class Field:
    def __init__(self, field_id, area_acres, soil_type):
        self.__field_id = int(field_id)
        self.__area_acres = 0.0
        self.__soil_type = ""
        self.__latitude = None
        self.__longitude = None
        self.__crops: list[Crop] = []                    # aggregation
        self.__expenses: list[Expense] = []              # composition
        self.__fertilizers: list[Fertilizer] = []        # aggregation
        self.__harvests: list[HarvestRecord] = []        # composition
        self.area = area_acres
        self.soil_type = soil_type

    @property
    def field_id(self):
        return self.__field_id

    @property
    def soil_type(self):
        return self.__soil_type

    @soil_type.setter
    def soil_type(self, value):
        if not isinstance(value, str) or not value.strip():
            raise InvalidInputError("Soil type cannot be empty.")
        self.__soil_type = value.strip()

    @property
    def area(self):
        return self.__area_acres

    @area.setter
    def area(self, area):
        try:
            area = float(area)
        except (TypeError, ValueError):
            raise InvalidInputError("Area must be a number.")
        if area <= 0:
            raise InvalidInputError("Area must be greater than zero.")
        self.__area_acres = area

    # ---- location (used for the weather forecast) -------------------
    @property
    def latitude(self):
        return self.__latitude

    @property
    def longitude(self):
        return self.__longitude

    @property
    def has_location(self):
        return self.__latitude is not None and self.__longitude is not None

    def set_location(self, latitude, longitude):
        try:
            lat, lon = float(latitude), float(longitude)
        except (TypeError, ValueError):
            raise InvalidInputError("Latitude and longitude must be numbers.")
        if not (-90 <= lat <= 90 and -180 <= lon <= 180):
            raise InvalidInputError("Latitude must be -90..90 and longitude -180..180.")
        self.__latitude, self.__longitude = lat, lon

    # ---- read-only views (copies, so callers cannot break the field) -
    @property
    def crops(self):
        return list(self.__crops)

    @property
    def expenses(self):
        return list(self.__expenses)

    @property
    def fertilizers(self):
        return list(self.__fertilizers)

    @property
    def harvests(self):
        return list(self.__harvests)

    # ---- adding parts -------------------------------------------------
    def add_crop(self, crop):
        if not isinstance(crop, Crop):
            raise InvalidInputError("Only a Crop object can be added.")
        self.__crops.append(crop)

    def add_expense(self, expense):
        if not isinstance(expense, Expense):
            raise InvalidInputError("Only an Expense object can be added.")
        self.__expenses.append(expense)

    def add_fertilizer(self, fertilizer):
        if not isinstance(fertilizer, Fertilizer):
            raise InvalidInputError("Only a Fertilizer object can be added.")
        self.__fertilizers.append(fertilizer)

    def add_harvest(self, record):
        if not isinstance(record, HarvestRecord):
            raise InvalidInputError("Only a HarvestRecord object can be added.")
        self.__harvests.append(record)

    # ---- totals ---------------------------------------------------------
    @property
    def total_fertilizer_cost(self):
        return sum(f.total_cost for f in self.__fertilizers)

    @property
    def total_expense(self):
        """Expenses (seed, labour, water) plus fertilizer cost."""
        return sum(e.calculate_cost() for e in self.__expenses) + self.total_fertilizer_cost

    @property
    def total_income(self):
        return sum(h.income for h in self.__harvests)
