"""Fertilizer bought for a field (aggregation: it can exist without the field)."""
from exception import InvalidInputError


class Fertilizer:
    def __init__(self, fert_type, quantity_kg, cost):
        """`cost` is the price of one kg."""
        if not isinstance(fert_type, str) or not fert_type.strip():
            raise InvalidInputError("Fertilizer type cannot be empty.")
        try:
            quantity, price = float(quantity_kg), float(cost)
        except (TypeError, ValueError):
            raise InvalidInputError("Quantity and cost must be numbers.")
        if quantity < 0 or price < 0:
            raise InvalidInputError("Quantity and cost cannot be negative.")
        self.__fert_type = fert_type.strip()
        self.__quantity_kg = quantity
        self.__cost_per_kg = price

    @property
    def fert_type(self):
        return self.__fert_type

    @property
    def quantity_kg(self):
        return self.__quantity_kg

    @property
    def cost_per_kg(self):
        return self.__cost_per_kg

    @property
    def total_cost(self):
        return self.__quantity_kg * self.__cost_per_kg

    def apply(self, field):
        """Use this fertilizer on a field (the field keeps a reference to it)."""
        field.add_fertilizer(self)
