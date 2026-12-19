"""Smoke tests of the Streamlit interface (app.py) with Streamlit's own AppTest."""
import datetime as dt
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

import seed_data
from database import DatabaseManager
from weather import Weather

APP_FILE = str(Path(__file__).resolve().parent.parent / "app.py")
PAGES = ["Dashboard", "Fields", "Expenses & Fertilizer", "Harvest",
         "Irrigation", "Crop Advisor", "Reports", "About"]


@pytest.fixture(autouse=True)
def offline_weather(monkeypatch):
    """No test talks to the internet: the forecast is always the same seven days."""
    rain = [0, 0, 3.2, 5.1, 0, 0, 0.4]
    days = [Weather(dt.date(2026, 12, 16) + dt.timedelta(days=i), r, 14.0)
            for i, r in enumerate(rain)]
    monkeypatch.setattr(Weather, "fetch_forecast", staticmethod(lambda lat, lon: days))


@pytest.fixture
def db_file(tmp_path, monkeypatch):
    path = tmp_path / "app_test.db"
    monkeypatch.setenv("SMART_FARMING_DB", str(path))
    return path


@pytest.fixture
def seeded(db_file):
    seed_data.generate(db_file)
    return db_file


def open_app():
    app = AppTest.from_file(APP_FILE, default_timeout=30)
    app.run()
    assert not app.exception
    return app


def go_to(app, page):
    app.sidebar.radio(key="page").set_value(page).run()
    assert not app.exception, [e.value for e in app.exception]
    return app


def stored_farmer(path, farmer_id=1):
    database = DatabaseManager(path)
    try:
        return database.load_farmer(farmer_id)
    finally:
        database.close()


def test_new_database_asks_the_farmer_to_register(db_file):
    app = open_app()
    assert app.text_input(key="reg_name")
    assert not app.sidebar.radio


def test_register_creates_the_farmer(db_file):
    app = open_app()
    app.text_input(key="reg_name").input("Hamid Ullah")
    app.text_input(key="reg_phone").input("0300-1112223")
    app.button(key="reg_submit").click().run()
    assert not app.exception
    assert stored_farmer(db_file).name == "Hamid Ullah"
    assert app.sidebar.radio(key="page")


def test_register_shows_the_error_of_a_bad_phone(db_file):
    app = open_app()
    app.text_input(key="reg_name").input("Hamid Ullah")
    app.text_input(key="reg_phone").input("abc")
    app.button(key="reg_submit").click().run()
    assert any("Phone" in e.value for e in app.error)


def test_sample_data_button_loads_the_farmers(db_file):
    app = open_app()
    app.sidebar.checkbox(key="seed_ok").check().run()
    app.sidebar.button(key="seed_btn").click().run()
    assert not app.exception
    assert stored_farmer(db_file).name == "Ali Khan"


@pytest.mark.parametrize("page", PAGES)
def test_every_page_opens_without_errors(seeded, page):
    app = open_app()
    go_to(app, page)
    assert not app.error


@pytest.mark.parametrize("page", PAGES)
def test_every_page_opens_for_a_farmer_without_fields(db_file, page):
    seed_data.generate(db_file)
    app = open_app()
    app.sidebar.number_input(key="farmer_number").set_value(4).run()
    app.text_input(key="reg_name").input("Empty Farmer")
    app.text_input(key="reg_phone").input("0300-0000001")
    app.button(key="reg_submit").click().run()
    go_to(app, page)
    assert not app.error


def test_dashboard_shows_the_total_profit(seeded):
    app = open_app()
    profit = stored_farmer(seeded).total_profit
    values = {m.label: m.value for m in app.metric}
    assert values["Total profit"] == f"Rs {profit:,.0f}"


def test_add_field_is_saved_in_the_database(seeded):
    app = open_app()
    go_to(app, "Fields")
    app.number_input(key="field_area").set_value(7.5)
    app.text_input(key="field_soil").input("clay")
    app.button(key="field_submit").click().run()
    assert not app.exception
    fields = stored_farmer(seeded).fields
    assert len(fields) == 3
    assert fields[-1].area == 7.5 and fields[-1].soil_type == "clay"
    assert fields[-1].field_id == 1001


def test_add_field_with_empty_soil_shows_an_error(seeded):
    app = open_app()
    go_to(app, "Fields")
    app.button(key="field_submit").click().run()
    assert any("Soil" in e.value for e in app.error)
    assert len(stored_farmer(seeded).fields) == 2


def test_a_new_field_of_one_farmer_never_replaces_the_field_of_another(seeded):
    app = open_app()
    app.sidebar.number_input(key="farmer_number").set_value(2).run()
    go_to(app, "Fields")
    app.text_input(key="field_soil").input("loam")
    app.button(key="field_submit").click().run()
    assert len(stored_farmer(seeded, 1).fields) == 2
    assert len(stored_farmer(seeded, 2).fields) == 3


def test_add_crop_to_a_field(seeded):
    app = open_app()
    go_to(app, "Fields")
    field = stored_farmer(seeded).fields[0]
    already = {c.name for c in field.crops}
    free = next(name for name in ["Wheat", "Rice", "Cotton", "Sugarcane"] if name not in already)
    app.selectbox(key="crop_name").set_value(free)
    app.button(key="crop_submit").click().run()
    assert free in {c.name for c in stored_farmer(seeded).fields[0].crops}


def test_the_same_crop_is_not_added_twice(seeded):
    app = open_app()
    go_to(app, "Fields")
    field = stored_farmer(seeded).fields[0]
    name = field.crops[0].name
    app.selectbox(key="crop_name").set_value(name)
    app.button(key="crop_submit").click().run()
    assert any("already" in w.value for w in app.warning)
    assert len(stored_farmer(seeded).fields[0].crops) == len(field.crops)


def test_add_seed_expense_changes_the_total(seeded):
    before = stored_farmer(seeded).fields[0].total_expense
    app = open_app()
    go_to(app, "Expenses & Fertilizer")
    app.number_input(key="exp_seed_kg").set_value(10)
    app.number_input(key="exp_seed_price").set_value(100)
    app.text_input(key="exp_desc_Seed").input("extra seed")
    app.button(key="exp_submit_Seed").click().run()
    assert not app.exception
    assert stored_farmer(seeded).fields[0].total_expense == pytest.approx(before + 1000)


def test_add_labour_expense_uses_workers_days_and_wage(seeded):
    before = stored_farmer(seeded).fields[0].total_expense
    app = open_app()
    go_to(app, "Expenses & Fertilizer")
    app.radio(key="exp_kind").set_value("Labour").run()
    app.number_input(key="exp_workers").set_value(3)
    app.number_input(key="exp_days").set_value(2)
    app.number_input(key="exp_wage").set_value(1000)
    app.button(key="exp_submit_Labour").click().run()
    assert stored_farmer(seeded).fields[0].total_expense == pytest.approx(before + 6000)


def test_add_water_expense(seeded):
    before = stored_farmer(seeded).fields[0].total_expense
    app = open_app()
    go_to(app, "Expenses & Fertilizer")
    app.radio(key="exp_kind").set_value("Water").run()
    app.number_input(key="exp_litres").set_value(50000)
    app.number_input(key="exp_rate").set_value(0.02)
    app.button(key="exp_submit_Water").click().run()
    assert stored_farmer(seeded).fields[0].total_expense == pytest.approx(before + 1000)


def test_add_fertilizer(seeded):
    before = stored_farmer(seeded).fields[0].total_fertilizer_cost
    app = open_app()
    go_to(app, "Expenses & Fertilizer")
    app.text_input(key="fert_type").input("DAP")
    app.number_input(key="fert_qty").set_value(20)
    app.number_input(key="fert_price").set_value(250)
    app.button(key="fert_submit").click().run()
    assert stored_farmer(seeded).fields[0].total_fertilizer_cost == pytest.approx(before + 5000)


def test_add_harvest_changes_the_income(seeded):
    before = stored_farmer(seeded).fields[0].total_income
    app = open_app()
    go_to(app, "Harvest")
    app.number_input(key="harvest_qty").set_value(100)
    app.number_input(key="harvest_price").set_value(50)
    app.button(key="harvest_submit").click().run()
    assert stored_farmer(seeded).fields[0].total_income == pytest.approx(before + 5000)


def test_edit_field_changes_area_and_soil(seeded):
    app = open_app()
    go_to(app, "Fields")
    field_id = stored_farmer(seeded).fields[0].field_id
    app.selectbox(key="edit_field").set_value(field_id).run()
    app.number_input(key=f"edit_area_{field_id}").set_value(9.0)
    app.text_input(key=f"edit_soil_{field_id}").input("sandy")
    app.button(key=f"edit_submit_{field_id}").click().run()
    field = stored_farmer(seeded).fields[0]
    assert field.area == 9.0 and field.soil_type == "sandy"


def test_irrigation_page_skips_the_rainy_days(seeded):
    app = open_app()
    go_to(app, "Irrigation")
    metrics = {m.label: m.value for m in app.metric}
    assert metrics["Days skipped (rain)"] == "2"
    assert metrics["Days to irrigate"] == "5"


def test_crop_advisor_recommends_a_crop_of_the_season(seeded):
    app = open_app()
    go_to(app, "Crop Advisor")
    app.radio(key="advisor_season").set_value("Kharif").run()
    assert not app.exception
    assert any("Recommended crop for Kharif" in s.value for s in app.success)
