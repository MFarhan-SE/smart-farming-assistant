import datetime as dt

import pytest

from exception import InvalidInputError
from expenses import Expense, SeedExpense, LabourExpense, WaterExpense

TODAY = dt.date(2026, 12, 15)


def test_expense_is_abstract(wheat):
    with pytest.raises(TypeError):
        Expense(TODAY, "x", wheat)


def test_each_subclass_calculates_its_own_cost(wheat):
    assert SeedExpense(TODAY, "s", wheat, 10, 150).calculate_cost() == 1500
    assert LabourExpense(TODAY, "l", wheat, 3, 5, 600).calculate_cost() == 9000
    assert WaterExpense(TODAY, "w", wheat, 1000, 0.5).calculate_cost() == 500


def test_polymorphism_one_call_for_all_types(wheat):
    expenses = [SeedExpense(TODAY, "s", wheat, 1, 10), LabourExpense(TODAY, "l", wheat, 1, 1, 20),
                WaterExpense(TODAY, "w", wheat, 10, 3)]
    assert sum(e.calculate_cost() for e in expenses) == 60


def test_common_data(wheat):
    e = SeedExpense(TODAY, "  good seed ", wheat, 1, 1)
    assert (e.date, e.description, e.crop, e.kind) == (TODAY, "good seed", wheat, "seed")
    e.description = "new text"
    assert e.description == "new text"


def test_subclass_data(wheat):
    labour = LabourExpense(TODAY, "l", wheat, 3, 5, 600)
    assert (labour.workers, labour.days, labour.daily_wage) == (3, 5, 600)
    water = WaterExpense(TODAY, "w", wheat, 1000, 0.5)
    assert (water.litres, water.rate_per_litre) == (1000, 0.5)


def test_expense_needs_a_crop_and_a_date(wheat):
    with pytest.raises(InvalidInputError):
        SeedExpense(TODAY, "s", "wheat", 1, 1)
    with pytest.raises(InvalidInputError):
        SeedExpense("2026-12-15", "s", wheat, 1, 1)


@pytest.mark.parametrize("args", [(-1, 10), (1, -10), ("x", 10)])
def test_negative_or_bad_numbers_are_rejected(wheat, args):
    with pytest.raises(InvalidInputError):
        SeedExpense(TODAY, "s", wheat, *args)
