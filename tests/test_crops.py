import datetime as dt

import pytest

from crops import (Crop, Cotton, Rice, Sugarcane, Wheat, LITRES_PER_MM_PER_ACRE,
                   create_crop, load_crops_from_csv)
from exception import InvalidInputError

ROW = {"name": "Wheat", "season": "Rabi", "growing_days": "150", "water_need": "450",
       "fertilizer_need": "120", "average_yield": "1200", "frost_limit_c": "2"}


def test_csv_gives_the_four_crop_classes():
    crops = load_crops_from_csv()
    assert [type(c) for c in crops] == [Wheat, Rice, Cotton, Sugarcane]


def test_crop_is_abstract():
    with pytest.raises(TypeError):
        Crop(ROW)


def test_crop_data_comes_from_the_csv_row(wheat):
    assert (wheat.name, wheat.season, wheat.growing_days) == ("Wheat", "Rabi", 150)
    assert wheat.water_need == 450 and wheat.fertilizer_need == 120
    assert wheat.average_yield == 1200


def test_create_crop_ignores_case_and_rejects_unknown():
    assert create_crop("  sUgArCaNe ").name == "Sugarcane"
    with pytest.raises(InvalidInputError):
        create_crop("banana")


def test_water_need_is_polymorphic_and_uses_area(wheat, rice):
    assert wheat.calculate_water_need(2) == pytest.approx(450 * LITRES_PER_MM_PER_ACRE * 2)
    assert rice.calculate_water_need(2) == pytest.approx(1200 * LITRES_PER_MM_PER_ACRE * 2)
    with pytest.raises(InvalidInputError):
        wheat.calculate_water_need(0)


def test_set_water_need_validates(wheat):
    wheat.water_need = 500
    assert wheat.water_need == 500
    with pytest.raises(InvalidInputError):
        wheat.water_need = -1


def test_wheat_frost_check(wheat):
    assert wheat.check_frost_risk(1.0) is True
    assert wheat.check_frost_risk(2.0) is True
    assert wheat.check_frost_risk(5.0) is False


def test_rice_flood_irrigation(rice):
    assert rice.flood_depth_cm == 10
    assert rice.flood_irrigation(1) == pytest.approx(100 * LITRES_PER_MM_PER_ACRE)


def test_cotton_spray_schedule():
    cotton = create_crop("cotton")
    start = dt.date(2026, 6, 1)
    dates = cotton.schedule_pest_spray(start)
    assert dates[0] == start + dt.timedelta(days=14)
    assert len(dates) == 12 and dates[-1] < start + dt.timedelta(days=cotton.growing_days)


def test_sugarcane_cycle():
    assert create_crop("sugarcane").cycle_months == 11


def test_subclass_extra_can_be_given_directly():
    assert Wheat(ROW, frost_limit_c=0).frost_limit_c == 0


@pytest.mark.parametrize("change", [
    {"season": "Summer"}, {"name": " "}, {"growing_days": "0"},
    {"water_need": "abc"}, {"average_yield": "-5"}])
def test_bad_crop_data_is_rejected(change):
    with pytest.raises(InvalidInputError):
        Wheat({**ROW, **change})


def test_missing_column_is_rejected():
    row = dict(ROW)
    del row["water_need"]
    with pytest.raises(InvalidInputError):
        Wheat(row)


def test_missing_csv_file_is_rejected(tmp_path):
    with pytest.raises(InvalidInputError):
        load_crops_from_csv(tmp_path / "nope.csv")
