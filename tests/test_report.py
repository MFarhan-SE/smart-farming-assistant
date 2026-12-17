import pytest

from exception import FarmError, InvalidInputError
from field import Field
from models import Farmer
from report import Report


def test_profit_of_a_field(farmer):
    assert Report().calculate_profit(farmer.fields[0]) == 58000


def test_profit_per_crop_uses_each_crops_own_expenses(farmer):
    # wheat: 40000 - (seed 1500 + water 500) - half of fertilizer 1000
    # rice : 30000 - labour 9000 - half of fertilizer 1000
    per_crop = Report().profit_per_crop(farmer.fields[0])
    assert per_crop == {"Rice": 20500, "Wheat": 37500}


def test_profit_per_crop_adds_up_to_field_profit(farmer):
    field = farmer.fields[0]
    assert sum(Report().profit_per_crop(field).values()) == Report().calculate_profit(field)


def test_profit_per_crop_of_an_empty_field():
    assert Report().profit_per_crop(Field(1, 1, "loam")) == {}


def test_generate_report_text(farmer):
    text = Report().generate_report(farmer)
    assert "PROFIT REPORT - Ali Khan" in text
    assert "Income : Rs 70,000.00" in text and "Expense: Rs 12,000.00" in text
    assert "- Wheat: Rs 37,500.00" in text
    assert "TOTAL PROFIT: Rs 58,000.00" in text


def test_report_for_farmer_without_fields():
    assert "TOTAL PROFIT: Rs 0.00" in Report().generate_report(Farmer("Ali", "0300-1", 1))


def test_chart_is_saved_as_png(farmer, tmp_path):
    target = tmp_path / "chart.png"
    Report().plot_profit_chart(farmer.fields[0], save_path=target)
    assert target.stat().st_size > 0


def test_chart_needs_data():
    with pytest.raises(InvalidInputError):
        Report().plot_profit_chart(Field(1, 1, "loam"))
