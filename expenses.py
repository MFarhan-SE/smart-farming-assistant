"""Expense classes: abstract Expense with SeedExpense, LabourExpense, WaterExpense.

The cost is never stored. Every subclass calculates it from its own data
(calculate_cost), which is the polymorphic part of the design.
"""
from abc import ABC, abstractmethod
import datetime as dt

from crops import Crop
from exception import InvalidInputError


def _non_negative(value, label):
    try:
        number = float(value)
    except (TypeError, ValueError):
        raise InvalidInputError(f"{label} must be a number.")
    if number < 0:
        raise InvalidInputError(f"{label} cannot be negative.")
    return number


class Expense(ABC):
    """Abstract base class for all expenses of a field."""

    kind = "expense"          # short name used when saving to the database

    def __init__(self, date, description, crop):
        if not isinstance(date, dt.date):
            raise InvalidInputError("Date must be a date object.")
        if not isinstance(crop, Crop):
            raise InvalidInputError("An expense must belong to a crop.")
        self.__date = date
        self.__description = ""
        self.__crop = crop
        self.description = description

    @property
    def date(self):
        return self.__date

    @property
    def description(self):
        return self.__description

    @description.setter
    def description(self, text):
        if not isinstance(text, str):
            raise InvalidInputError("Description must be text.")
        self.__description = text.strip()

    @property
    def crop(self):
        return self.__crop

    @abstractmethod
    def calculate_cost(self):
        """Total cost in rupees, worked out from the subclass's own data."""


class SeedExpense(Expense):
    kind = "seed"

    def __init__(self, date, description, crop, seed_kg, price_per_kg):
        super().__init__(date, description, crop)
        self.__seed_kg = _non_negative(seed_kg, "Seed quantity")
        self.__price_per_kg = _non_negative(price_per_kg, "Seed price")

    @property
    def seed_kg(self):
        return self.__seed_kg

    @property
    def price_per_kg(self):
        return self.__price_per_kg

    def calculate_cost(self):
        return self.__seed_kg * self.__price_per_kg


class LabourExpense(Expense):
    kind = "labour"

    def __init__(self, date, description, crop, workers, days, daily_wage):
        super().__init__(date, description, crop)
        self.__workers = int(_non_negative(workers, "Workers"))
        self.__days = int(_non_negative(days, "Days"))
        self.__daily_wage = _non_negative(daily_wage, "Daily wage")

    @property
    def workers(self):
        return self.__workers

    @property
    def days(self):
        return self.__days

    @property
    def daily_wage(self):
        return self.__daily_wage

    def calculate_cost(self):
        return self.__workers * self.__days * self.__daily_wage


class WaterExpense(Expense):
    kind = "water"

    def __init__(self, date, description, crop, litres, rate_per_litre):
        super().__init__(date, description, crop)
        self.__litres = _non_negative(litres, "Water quantity")
        self.__rate_per_litre = _non_negative(rate_per_litre, "Water rate")

    @property
    def litres(self):
        return self.__litres

    @property
    def rate_per_litre(self):
        return self.__rate_per_litre

    def calculate_cost(self):
        return self.__litres * self.__rate_per_litre


EXPENSE_CLASSES = {"seed": SeedExpense, "labour": LabourExpense, "water": WaterExpense}
