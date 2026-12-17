import pytest

from exception import InvalidInputError
from fertilizer import Fertilizer
from field import Field
from models import AgriExpert, Farmer, Person


# ---- Field ------------------------------------------------------------------
def test_field_basics():
    field = Field(3, "5.5", " clay ")
    assert (field.field_id, field.area, field.soil_type) == (3, 5.5, "clay")
    assert not field.has_location and field.latitude is None


@pytest.mark.parametrize("area", [0, -2, "big", None])
def test_field_area_is_validated(area):
    with pytest.raises(InvalidInputError):
        Field(1, area, "loam")


def test_field_location():
    field = Field(1, 1, "loam")
    field.set_location("31.5", 74.3)
    assert (field.latitude, field.longitude, field.has_location) == (31.5, 74.3, True)
    for bad in [(95, 10), (10, 200), ("a", 1)]:
        with pytest.raises(InvalidInputError):
            field.set_location(*bad)


def test_field_totals_include_fertilizer(farmer):
    field = farmer.fields[0]
    assert field.total_fertilizer_cost == 1000
    assert field.total_expense == 12000
    assert field.total_income == 70000


def test_field_only_accepts_the_right_objects(wheat):
    field = Field(1, 1, "loam")
    with pytest.raises(InvalidInputError):
        field.add_crop("wheat")
    with pytest.raises(InvalidInputError):
        field.add_expense(wheat)
    with pytest.raises(InvalidInputError):
        field.add_fertilizer(wheat)
    with pytest.raises(InvalidInputError):
        field.add_harvest(wheat)


def test_field_lists_are_copies(wheat):
    field = Field(1, 1, "loam")
    field.add_crop(wheat)
    field.crops.clear()
    assert field.crops == [wheat]


# ---- Person / Farmer / AgriExpert -----------------------------------------
def test_person_is_abstract():
    with pytest.raises(TypeError):
        Person("Ali", "0300-1234567")


def test_farmer_and_expert_get_info():
    farmer = Farmer("  Ali ", "0300-1234567", "1")
    assert farmer.name == "Ali" and farmer.farmer_id == 1
    assert "Farmer #1" in farmer.get_info()
    expert = AgriExpert("Dr Khan", "+92-300-1111111", "wheat")
    assert "wheat" in expert.get_info()


def test_farmer_accepts_a_field_and_rejects_duplicates_and_others():
    farmer = Farmer("Ali", "0300-1234567", 1)
    farmer.add_field(Field(1, 2, "loam"))          # regression: used to be refused
    assert len(farmer.fields) == 1
    with pytest.raises(InvalidInputError):
        farmer.add_field(Field(1, 3, "clay"))
    with pytest.raises(InvalidInputError):
        farmer.add_field("field")


def test_farmer_total_profit(farmer):
    assert farmer.total_profit == 58000


def test_agri_expert_specialization_regression():
    expert = AgriExpert("Dr Khan", "0300-1111111", "wheat")
    assert expert.specialization == "wheat"         # used to raise AttributeError
    expert.specialization = " cotton "
    assert expert.specialization == "cotton"
    with pytest.raises(InvalidInputError):
        expert.specialization = ""


@pytest.mark.parametrize("name,phone", [("", "0300-1"), ("Ali", "abc"), ("Ali", None), (None, "0300")])
def test_person_validation(name, phone):
    with pytest.raises(InvalidInputError):
        Farmer(name, phone, 1)


def test_agri_expert_advice(forecast):
    advice = AgriExpert("Dr Khan", "0300-1111111", "wheat").advise_crop("rabi", forecast)
    assert "Wheat" in advice and "Rabi" in advice
