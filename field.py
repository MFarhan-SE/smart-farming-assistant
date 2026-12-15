from crops import Crop
from models import Expense,Fertilizer,HarvestRecord
from exception import InvalidInputError

class Field:
    def __init__(self, field_id, area_acres, soil_type):
        self.__field_id = int(field_id)
        self.__area_acres = 0.0
        self.__soil_type = soil_type
        self.__crops: list[Crop] = []                    # aggregation
        self.__expenses: list[Expense] = []              # composition
        self.__fertilizers: list[Fertilizer] = []        # aggregation
        self.__harvests: list[HarvestRecord] = []        # composition
        self.area = area_acres

    @property
    def field_id(self):
        return self.__field_id

    @property
    def soil_type(self):
        return self.__soil_type

    @property
    def area(self):
        return self.__area_acres

    @area.setter
    def area(self, area):
        if float(area) <= 0:
            raise InvalidInputError("Area must be greater than zero.")
        self.__area_acres = float(area)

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

    def add_crop(self, crop: Crop):
        self.__crops.append(crop)

    def add_expense(self, expense: Expense):
        self.__expenses.append(expense)

    def add_fertilizer(self, fertilizer: Fertilizer):
        self.__fertilizers.append(fertilizer)

    def add_harvest(self, record: HarvestRecord):
        self.__harvests.append(record)

    @property
    def total_expense(self):
        return (sum(e.calculate_cost() for e in self.__expenses)
                + sum(f.total_cost for f in self.__fertilizers))

    @property
    def total_income(self):
        return sum(h.income for h in self.__harvests)