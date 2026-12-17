"""People of the system: abstract Person, Farmer and AgriExpert.

The other classes live in their own modules (field.py, crops.py,
expenses.py, fertilizer.py, harvest.py, weather.py, irrigation.py,
report.py, database.py, recommender.py, menu.py).
"""
from abc import ABC, abstractmethod

from exception import InvalidInputError
from field import Field


class Person(ABC):
    """Abstract base class for Farmer and AgriExpert."""

    def __init__(self, name, phone):
        self.__name = ""
        self.__phone = ""
        self.name = name
        self.phone = phone

    @property
    def name(self):
        return self.__name

    @name.setter
    def name(self, name):
        if not isinstance(name, str) or not name.strip():
            raise InvalidInputError("Name cannot be empty.")
        self.__name = name.strip()

    @property
    def phone(self):
        return self.__phone

    @phone.setter
    def phone(self, phone):
        digits = phone.replace("-", "").replace("+", "") if isinstance(phone, str) else ""
        if not digits.isdigit():
            raise InvalidInputError("Phone must contain only digits, '+' or '-'.")
        self.__phone = phone

    @abstractmethod
    def get_info(self):
        """A one-line description of the person."""


class Farmer(Person):
    def __init__(self, name, phone, farmer_id):
        super().__init__(name, phone)
        self.__farmer_id = int(farmer_id)
        self.__fields: list[Field] = []              # composition

    @property
    def farmer_id(self):
        return self.__farmer_id

    @property
    def fields(self):
        return list(self.__fields)

    def add_field(self, field):
        if not isinstance(field, Field):
            raise InvalidInputError("Only a Field object can be added.")
        if any(f.field_id == field.field_id for f in self.__fields):
            raise InvalidInputError(f"Field {field.field_id} already exists.")
        self.__fields.append(field)

    @property
    def total_profit(self):
        return sum(f.total_income - f.total_expense for f in self.__fields)

    def get_info(self):
        return (f"Farmer #{self.__farmer_id}: {self.name} "
                f"({self.phone}), fields: {len(self.__fields)}")


class AgriExpert(Person):
    def __init__(self, name, phone, specialization):
        super().__init__(name, phone)
        self.__specialization = ""
        self.specialization = specialization

    @property
    def specialization(self):
        return self.__specialization

    @specialization.setter
    def specialization(self, value):
        if not isinstance(value, str) or not value.strip():
            raise InvalidInputError("Specialization cannot be empty.")
        self.__specialization = value.strip()

    def advise_crop(self, season, weather):
        """Uses a CropRecommender to give a short piece of advice."""
        from crops import load_crops_from_csv          # local imports avoid circular imports
        from recommender import CropRecommender
        season = str(season).strip().title()
        best = CropRecommender(load_crops_from_csv()).recommend(season, weather)
        return (f"{self.name} ({self.__specialization}) advises growing "
                f"{best.name} this {season} season.")

    def get_info(self):
        return (f"Agri Expert: {self.name} ({self.phone}), "
                f"specialization: {self.__specialization}")
