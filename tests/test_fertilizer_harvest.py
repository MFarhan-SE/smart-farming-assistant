import datetime as dt

import pytest

from exception import InvalidInputError
from fertilizer import Fertilizer
from field import Field
from harvest import HarvestRecord

TODAY = dt.date(2026, 12, 15)


def test_fertilizer_total_cost():
    fert = Fertilizer("Urea", 50, 20)
    assert (fert.fert_type, fert.quantity_kg, fert.cost_per_kg) == ("Urea", 50, 20)
    assert fert.total_cost == 1000


def test_apply_adds_it_to_the_field():
    field = Field(1, 2, "loam")
    fert = Fertilizer("DAP", 10, 100)
    fert.apply(field)
    assert field.fertilizers == [fert]


@pytest.mark.parametrize("args", [("", 1, 1), ("Urea", -1, 1), ("Urea", 1, -1), ("Urea", "x", 1)])
def test_bad_fertilizer_is_rejected(args):
    with pytest.raises(InvalidInputError):
        Fertilizer(*args)


def test_harvest_income(wheat):
    record = HarvestRecord(wheat, 1000, 40, TODAY)
    assert record.income == 40000
    assert (record.crop, record.quantity_kg, record.price_kg, record.date) == (wheat, 1000, 40, TODAY)


def test_bad_harvest_is_rejected(wheat):
    with pytest.raises(InvalidInputError):
        HarvestRecord(wheat, -1, 40, TODAY)
    with pytest.raises(InvalidInputError):
        HarvestRecord("wheat", 1, 40, TODAY)
    with pytest.raises(InvalidInputError):
        HarvestRecord(wheat, 1, 40, "today")
