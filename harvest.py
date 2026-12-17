"""One harvest of a crop from a field (composition: owned by the Field)."""
import datetime as dt

from crops import Crop
from exception import InvalidInputError


class HarvestRecord:
    def __init__(self, crop, quantity_kg, price_kg, date):
        if not isinstance(crop, Crop):
            raise InvalidInputError("A harvest must belong to a crop.")
        if not isinstance(date, dt.date):
            raise InvalidInputError("Date must be a date object.")
        try:
            quantity, price = float(quantity_kg), float(price_kg)
        except (TypeError, ValueError):
            raise InvalidInputError("Quantity and price must be numbers.")
        if quantity < 0 or price < 0:
            raise InvalidInputError("Quantity and price cannot be negative.")
        self.__crop = crop
        self.__quantity_kg = quantity
        self.__price_kg = price
        self.__date = date

    @property
    def crop(self):
        return self.__crop

    @property
    def quantity_kg(self):
        return self.__quantity_kg

    @property
    def price_kg(self):
        return self.__price_kg

    @property
    def date(self):
        return self.__date

    @property
    def income(self):
        return self.__quantity_kg * self.__price_kg
