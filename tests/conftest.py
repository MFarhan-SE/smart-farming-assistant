import datetime as dt

import matplotlib
import pytest

matplotlib.use("Agg")          # charts are saved to files in tests, no window is opened

from crops import create_crop
from expenses import SeedExpense, LabourExpense, WaterExpense
from fertilizer import Fertilizer
from field import Field
from harvest import HarvestRecord
from models import Farmer
from weather import Weather

TODAY = dt.date(2026, 12, 15)


@pytest.fixture
def wheat():
    return create_crop("wheat")


@pytest.fixture
def rice():
    return create_crop("rice")


@pytest.fixture
def forecast():
    """Seven days: two rainy days (day 3 and 4)."""
    rain = [0, 0, 3.2, 5.1, 0, 0, 0.4]
    return [Weather(TODAY + dt.timedelta(days=i), r, 14.0) for i, r in enumerate(rain)]


@pytest.fixture
def farmer():
    """One farmer with one field that has crops, costs and harvests.

    Expenses : seed 1500 + labour 9000 + water 500 + fertilizer 1000 = 12000
    Income   : wheat 40000 + rice 30000                              = 70000
    """
    wheat, rice = create_crop("wheat"), create_crop("rice")
    field = Field(1, 5, "loam")
    field.set_location(31.52, 74.36)
    field.add_crop(wheat)
    field.add_crop(rice)
    field.add_expense(SeedExpense(TODAY, "wheat seed", wheat, 10, 150))
    field.add_expense(LabourExpense(TODAY, "planting", rice, 3, 5, 600))
    field.add_expense(WaterExpense(TODAY, "tube well", wheat, 1000, 0.5))
    Fertilizer("Urea", 50, 20).apply(field)
    field.add_harvest(HarvestRecord(wheat, 1000, 40, TODAY))
    field.add_harvest(HarvestRecord(rice, 500, 60, TODAY))
    farmer = Farmer("Ali Khan", "0300-1234567", 1)
    farmer.add_field(field)
    return farmer
