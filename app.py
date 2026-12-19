"""Streamlit web interface of the Smart Farming Assistant.

    streamlit run app.py

The interface is only a thin layer on top of the existing classes
(Farmer, Field, Crop, Expense, DatabaseManager, Report ...). No business
logic is repeated here: every number comes from the same objects that the
console menu and the tests use.
"""
import datetime as dt
import os
import tempfile
from contextlib import contextmanager
from pathlib import Path

import matplotlib

matplotlib.use("Agg")          # charts are saved to a file, no window is opened

import pandas as pd
import streamlit as st

import seed_data
from crops import CROP_CLASSES, Cotton, Rice, Sugarcane, Wheat, create_crop, load_crops_from_csv
from database import DEFAULT_DB_PATH, DatabaseManager
from exception import FarmError, InvalidInputError, WeatherAPIError
from expenses import LabourExpense, SeedExpense, WaterExpense
from fertilizer import Fertilizer
from field import Field
from harvest import HarvestRecord
from irrigation import IrrigationSchedule
from menu import DEFAULT_LOCATION, SAMPLE_WEATHER_CSV
from models import AgriExpert, Farmer
from recommender import CropRecommender
from report import Report
from weather import Weather

GREEN = "#2E7D32"
PAGES = ["Dashboard", "Fields", "Expenses & Fertilizer", "Harvest",
         "Irrigation", "Crop Advisor", "Reports", "About"]


# ---------------------------------------------------------------- database
def db_path():
    """The database file. Tests can point it somewhere else with an environment variable."""
    return Path(os.environ.get("SMART_FARMING_DB", DEFAULT_DB_PATH))


@contextmanager
def open_db():
    """A fresh DatabaseManager for one operation (SQLite connections must not be shared
    between the threads that Streamlit uses)."""
    database = DatabaseManager(db_path())
    try:
        yield database
    finally:
        database.close()


def current_farmer(farmer_id):
    """The farmer with this number (loaded once, then kept in the session), or None."""
    if st.session_state.get("loaded_id") != farmer_id:
        with open_db() as database:
            farmer = database.load_farmer(farmer_id) if database.farmer_exists(farmer_id) else None
        st.session_state["farmer"] = farmer
        st.session_state["loaded_id"] = farmer_id
    return st.session_state["farmer"]


def flash(message):
    """Show a success message after the next rerun."""
    st.session_state["flash"] = message


def run_action(farmer, action, message):
    """Run action(), save the farmer to the database and show `message`.
    A FarmError is shown to the user instead of crashing the page."""
    try:
        action()
        with open_db() as database:
            database.save_farmer(farmer)
    except FarmError as err:
        st.error(err.message)
        return
    flash(message)
    st.rerun()


# ---------------------------------------------------------------- helpers
def rs(amount):
    return f"Rs {amount:,.0f}"


def pick_field(farmer, key):
    fields = farmer.fields
    if not fields:
        st.info("Add a field first (Fields page).")
        return None
    by_id = {f.field_id: f for f in fields}
    field_id = st.selectbox(
        "Field", list(by_id), key=key,
        format_func=lambda i: f"Field {i} - {by_id[i].area:g} acres, {by_id[i].soil_type}")
    return by_id[field_id]


def pick_crop(field, key):
    crops = field.crops
    if not crops:
        st.info("This field has no crop yet. Add one on the Fields page.")
        return None
    number = st.selectbox("Crop", range(len(crops)), key=f"{key}_{field.field_id}",
                          format_func=lambda i: crops[i].name)
    return crops[number]


def next_field_id(farmer):
    """Field ids are unique in the whole database, so every farmer gets an own range."""
    return max([f.field_id for f in farmer.fields] + [farmer.farmer_id * 1000]) + 1


@st.cache_data(ttl=3600, show_spinner="Loading weather forecast...")
def load_forecast(lat, lon):
    """Forecast from Open-Meteo; the sample CSV is used when the API cannot be reached."""
    try:
        return Weather.fetch_forecast(lat, lon), "Open-Meteo", ""
    except WeatherAPIError as err:
        return Weather.load_from_csv(SAMPLE_WEATHER_CSV), SAMPLE_WEATHER_CSV.name, err.message


def forecast_for(field=None):
    if field is not None and field.latitude is not None:
        lat, lon = field.latitude, field.longitude
    else:
        lat, lon = DEFAULT_LOCATION
    forecast, source, problem = load_forecast(lat, lon)
    if problem:
        st.warning(f"The weather API is not reachable, so sample data from {source} is shown.")
    return forecast


def forecast_table(forecast):
    return pd.DataFrame([
        {"Date": w.date, "Temp (°C)": w.temp_c, "Rain (mm)": w.rain_mm,
         "Irrigation": "Skip (rain)" if w.will_rain() else "Water"}
        for w in forecast])


def expense_table(field):
    return pd.DataFrame([
        {"Date": e.date, "Type": e.kind.title(), "Crop": e.crop.name,
         "Description": e.description, "Cost (Rs)": e.calculate_cost()}
        for e in field.expenses])


def harvest_table(field):
    return pd.DataFrame([
        {"Date": h.date, "Crop": h.crop.name, "Quantity (kg)": h.quantity_kg,
         "Price per kg (Rs)": h.price_kg, "Income (Rs)": h.income}
        for h in field.harvests])


def show_table(frame, empty_text):
    if frame.empty:
        st.caption(empty_text)
    else:
        st.dataframe(frame, hide_index=True, width="stretch")


# ---------------------------------------------------------------- register
def page_register(farmer_id):
    st.header("Welcome to the Smart Farming Assistant")
    st.write(f"There is no farmer with number {farmer_id} yet. Register to start, "
             "or load the sample farmers from the sidebar.")
    with st.form("register", clear_on_submit=True):
        name = st.text_input("Your name", key="reg_name")
        phone = st.text_input("Phone", placeholder="0300-1234567", key="reg_phone")
        submitted = st.form_submit_button("Register", key="reg_submit")
    if submitted:
        try:
            farmer = Farmer(name, phone, farmer_id)
            with open_db() as database:
                database.save_farmer(farmer)
        except FarmError as err:
            st.error(err.message)
            return
        st.session_state["farmer"] = farmer
        flash(f"Welcome, {farmer.name}!")
        st.rerun()


def sidebar_tools():
    with st.sidebar.expander("Database"):
        st.caption(f"File: {db_path().name}")
        st.write("Load three sample farmers (numbers 1, 2 and 3) for testing.")
        sure = st.checkbox("Overwrite farmers 1-3 if they exist", key="seed_ok")
        if st.button("Load sample data", disabled=not sure, key="seed_btn"):
            seed_data.generate(db_path())
            st.session_state["loaded_id"] = None          # force a reload
            flash("Sample data loaded.")
            st.rerun()


# ---------------------------------------------------------------- dashboard
def page_dashboard(farmer):
    st.header(f"Welcome, {farmer.name}")
    fields = farmer.fields
    income = sum(f.total_income for f in fields)
    expense = sum(f.total_expense for f in fields)
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Fields", len(fields))
    c2.metric("Total income", rs(income))
    c3.metric("Total expenses", rs(expense))
    c4.metric("Total profit", rs(farmer.total_profit))
    if not fields:
        st.info("Start on the Fields page: add your first field and its crops.")
        return

    report = Report()
    left, right = st.columns(2)
    with left:
        st.subheader("Profit per field")
        st.bar_chart(pd.Series({f"Field {f.field_id}": report.calculate_profit(f) for f in fields},
                               name="Profit (Rs)"), color=GREEN)
    with right:
        st.subheader("Profit per crop")
        per_crop = {}
        for f in fields:
            for name, profit in report.profit_per_crop(f).items():
                per_crop[name] = per_crop.get(name, 0.0) + profit
        if per_crop:
            st.bar_chart(pd.Series(per_crop, name="Profit (Rs)"), color=GREEN)
        else:
            st.caption("No crop data yet.")

    st.subheader("Weather forecast")
    located = [f for f in fields if f.latitude is not None]
    forecast = forecast_for((located or fields)[0])
    rainy = [w for w in forecast if w.will_rain()]
    if rainy:
        st.info(f"Rain is expected on {rainy[0].date:%d %b}. "
                "The irrigation planner skips watering on rainy days.")
    else:
        st.info("No significant rain is expected in the next days.")
    show_table(forecast_table(forecast), "No forecast available.")


# ---------------------------------------------------------------- fields
def page_fields(farmer):
    st.header("Fields and crops")
    report = Report()
    rows = [{"Field": f.field_id, "Area (acres)": f.area, "Soil": f.soil_type,
             "Location": (f"{f.latitude:.2f}, {f.longitude:.2f}" if f.latitude is not None else "-"),
             "Crops": ", ".join(c.name for c in f.crops) or "-",
             "Income (Rs)": f.total_income, "Expense (Rs)": f.total_expense,
             "Profit (Rs)": report.calculate_profit(f)} for f in farmer.fields]
    show_table(pd.DataFrame(rows), "You have no fields yet. Add one below.")

    add_tab, crop_tab, edit_tab = st.tabs(["Add field", "Add crop to a field", "Edit a field"])

    with add_tab:
        with st.form("add_field", clear_on_submit=True):
            area = st.number_input("Area (acres)", min_value=0.1, value=1.0, step=0.5, key="field_area")
            soil = st.text_input("Soil type", placeholder="loam, clay, sandy loam ...", key="field_soil")
            st.caption("Location is optional. It is used for the weather forecast.")
            c1, c2 = st.columns(2)
            lat = c1.number_input("Latitude", value=None, min_value=-90.0, max_value=90.0,
                                  format="%.4f", key="field_lat")
            lon = c2.number_input("Longitude", value=None, min_value=-180.0, max_value=180.0,
                                  format="%.4f", key="field_lon")
            submitted = st.form_submit_button("Add field", key="field_submit")
        if submitted:
            def add_field():
                field = Field(next_field_id(farmer), area, soil)
                if lat is not None or lon is not None:
                    if lat is None or lon is None:
                        raise InvalidInputError("Enter both latitude and longitude, or neither.")
                    field.set_location(lat, lon)
                farmer.add_field(field)
            run_action(farmer, add_field, "Field added.")

    with crop_tab:
        field = pick_field(farmer, "crop_field")
        if field is not None:
            name = st.selectbox("Crop", list(CROP_CLASSES), key="crop_name")
            if st.button("Add crop", key="crop_submit"):
                if any(c.name == name for c in field.crops):
                    st.warning(f"{name} is already in field {field.field_id}.")
                else:
                    run_action(farmer, lambda: field.add_crop(create_crop(name)),
                               f"{name} added to field {field.field_id}.")

    with edit_tab:
        field = pick_field(farmer, "edit_field")
        if field is not None:
            fid = field.field_id
            with st.form(f"edit_field_{fid}"):
                area = st.number_input("Area (acres)", min_value=0.1, value=float(field.area),
                                       step=0.5, key=f"edit_area_{fid}")
                soil = st.text_input("Soil type", value=field.soil_type, key=f"edit_soil_{fid}")
                c1, c2 = st.columns(2)
                lat = c1.number_input("Latitude", value=field.latitude, min_value=-90.0,
                                      max_value=90.0, format="%.4f", key=f"edit_lat_{fid}")
                lon = c2.number_input("Longitude", value=field.longitude, min_value=-180.0,
                                      max_value=180.0, format="%.4f", key=f"edit_lon_{fid}")
                submitted = st.form_submit_button("Save changes", key=f"edit_submit_{fid}")
            if submitted:
                def edit_field():
                    field.area = area
                    field.soil_type = soil
                    if lat is not None and lon is not None:
                        field.set_location(lat, lon)
                run_action(farmer, edit_field, f"Field {fid} updated.")


# ---------------------------------------------------------------- expenses
def page_expenses(farmer):
    st.header("Expenses and fertilizer")
    field = pick_field(farmer, "exp_field")
    if field is None:
        return
    st.metric("Total expenses of this field", rs(field.total_expense))
    expense_tab, fert_tab = st.tabs(["Add expense", "Add fertilizer"])

    with expense_tab:
        if not field.crops:
            st.info("Add a crop to this field first, because every expense belongs to a crop.")
        else:
            kind = st.radio("Type", ["Seed", "Labour", "Water"], horizontal=True, key="exp_kind")
            with st.form(f"add_expense_{kind}", clear_on_submit=True):
                crops = field.crops
                crop_no = st.selectbox("Crop", range(len(crops)), key=f"exp_crop_{kind}",
                                       format_func=lambda i: crops[i].name)
                date = st.date_input("Date", value=dt.date.today(), key=f"exp_date_{kind}")
                desc = st.text_input("Description", key=f"exp_desc_{kind}")
                if kind == "Seed":
                    a = st.number_input("Seed (kg)", min_value=0.0, value=0.0, step=1.0, key="exp_seed_kg")
                    b = st.number_input("Price per kg (Rs)", min_value=0.0, value=0.0, step=10.0, key="exp_seed_price")
                    c = None
                elif kind == "Labour":
                    a = st.number_input("Workers", min_value=0, value=1, step=1, key="exp_workers")
                    c = st.number_input("Days", min_value=0, value=1, step=1, key="exp_days")
                    b = st.number_input("Daily wage (Rs)", min_value=0.0, value=0.0, step=50.0, key="exp_wage")
                else:
                    a = st.number_input("Water (litres)", min_value=0.0, value=0.0, step=1000.0, key="exp_litres")
                    b = st.number_input("Rate per litre (Rs)", min_value=0.0, value=0.0, step=0.01,
                                        format="%.4f", key="exp_rate")
                    c = None
                submitted = st.form_submit_button("Add expense", key=f"exp_submit_{kind}")
            if submitted:
                crop = crops[crop_no]

                def add_expense():
                    if kind == "Seed":
                        expense = SeedExpense(date, desc, crop, a, b)
                    elif kind == "Labour":
                        expense = LabourExpense(date, desc, crop, a, c, b)
                    else:
                        expense = WaterExpense(date, desc, crop, a, b)
                    field.add_expense(expense)
                run_action(farmer, add_expense, f"{kind} expense added.")
        show_table(expense_table(field), "No expenses recorded for this field.")

    with fert_tab:
        with st.form("add_fertilizer", clear_on_submit=True):
            fert_type = st.text_input("Fertilizer type", placeholder="Urea, DAP ...", key="fert_type")
            quantity = st.number_input("Quantity (kg)", min_value=0.0, value=0.0, step=10.0, key="fert_qty")
            price = st.number_input("Cost per kg (Rs)", min_value=0.0, value=0.0, step=10.0, key="fert_price")
            submitted = st.form_submit_button("Add fertilizer", key="fert_submit")
        if submitted:
            run_action(farmer, lambda: Fertilizer(fert_type, quantity, price).apply(field),
                       "Fertilizer added.")
        fert_rows = [{"Type": f.fert_type, "Quantity (kg)": f.quantity_kg,
                      "Cost per kg (Rs)": f.cost_per_kg, "Total (Rs)": f.total_cost}
                     for f in field.fertilizers]
        show_table(pd.DataFrame(fert_rows), "No fertilizer recorded for this field.")


# ---------------------------------------------------------------- harvest
def page_harvest(farmer):
    st.header("Harvest records")
    field = pick_field(farmer, "harvest_field")
    if field is None:
        return
    st.metric("Total income of this field", rs(field.total_income))
    crops = field.crops
    if not crops:
        st.info("Add a crop to this field first.")
    else:
        with st.form("add_harvest", clear_on_submit=True):
            crop_no = st.selectbox("Crop", range(len(crops)), key="harvest_crop",
                                   format_func=lambda i: crops[i].name)
            quantity = st.number_input("Quantity (kg)", min_value=0.0, value=0.0, step=50.0, key="harvest_qty")
            price = st.number_input("Price per kg (Rs)", min_value=0.0, value=0.0, step=5.0, key="harvest_price")
            date = st.date_input("Date", value=dt.date.today(), key="harvest_date")
            submitted = st.form_submit_button("Record harvest", key="harvest_submit")
        if submitted:
            run_action(farmer,
                       lambda: field.add_harvest(HarvestRecord(crops[crop_no], quantity, price, date)),
                       "Harvest recorded.")
    show_table(harvest_table(field), "No harvest recorded for this field.")


# ---------------------------------------------------------------- irrigation
def page_irrigation(farmer):
    st.header("Smart irrigation planner")
    field = pick_field(farmer, "irr_field")
    if field is None:
        return
    crop = pick_crop(field, "irr_crop")
    if crop is None:
        return
    forecast = forecast_for(field)
    entries = IrrigationSchedule(field, crop).create_schedule(forecast)

    skipped = sum(1 for e in entries if e["litres"] == 0)
    c1, c2, c3 = st.columns(3)
    c1.metric("Water need of the season", f"{crop.calculate_water_need(field.area):,.0f} L")
    c2.metric("Days to irrigate", len(entries) - skipped)
    c3.metric("Days skipped (rain)", skipped)

    left, right = st.columns([3, 2])
    with left:
        st.subheader("Schedule")
        st.dataframe(pd.DataFrame([{"Date": e["date"], "Action": e["action"], "Litres": e["litres"]}
                                   for e in entries]),
                     hide_index=True, width="stretch",
                     column_config={"Litres": st.column_config.NumberColumn(format="localized")})
    with right:
        st.subheader("Expected rain (mm)")
        st.bar_chart(pd.Series({w.date.strftime("%d %b"): w.rain_mm for w in forecast}, name="Rain (mm)"), color=GREEN)

    st.subheader(f"{crop.name} specific advice")
    if isinstance(crop, Wheat):
        coldest = min(w.temp_c for w in forecast)
        if crop.check_frost_risk(coldest):
            st.error(f"Frost risk: the forecast goes down to {coldest:.1f} °C "
                     f"(limit {crop.frost_limit_c:g} °C).")
        else:
            st.success(f"No frost risk. The coldest day is {coldest:.1f} °C "
                       f"(frost limit {crop.frost_limit_c:g} °C).")
    elif isinstance(crop, Rice):
        st.info(f"Flooding the field once to {crop.flood_depth_cm:g} cm needs "
                f"{crop.flood_irrigation(field.area):,.0f} litres.")
    elif isinstance(crop, Cotton):
        dates = crop.schedule_pest_spray()
        st.info(f"Spray against pests every {crop.spray_gap_days} days. Next sprays: "
                + ", ".join(f"{d:%d %b}" for d in dates[:5]))
    elif isinstance(crop, Sugarcane):
        st.info(f"Sugarcane stays in the field for about {crop.cycle_months} months, "
                "so plan its water for the whole cycle.")


# ---------------------------------------------------------------- advisor
def default_season():
    return "Rabi" if dt.date.today().month in (10, 11, 12, 1, 2, 3) else "Kharif"


def page_advisor(farmer):
    st.header("Crop advisor")
    seasons = ["Rabi", "Kharif"]
    season = st.radio("Season", seasons, index=seasons.index(default_season()),
                      horizontal=True, key="advisor_season")
    fields = farmer.fields
    located = [f for f in fields if f.latitude is not None]
    forecast = forecast_for((located or fields or [None])[0])

    crops = load_crops_from_csv()
    recommender = CropRecommender(crops)
    best = recommender.recommend(season, forecast)
    st.success(f"Recommended crop for {season}: **{best.name}**")
    st.write(AgriExpert("Agri Expert", "0300-0000000", "General crops").advise_crop(season, forecast))

    st.subheader(f"Scores of the {season} crops")
    scores = pd.DataFrame([{"Crop": c.name, "Score": recommender.score_crop(c, forecast)}
                           for c in crops if c.season == season])
    st.dataframe(scores, hide_index=True, width="stretch",
                 column_config={"Score": st.column_config.ProgressColumn(
                     "Score (0-100)", min_value=0, max_value=100, format="%.0f")})
    st.caption("The score uses the season, the expected rain and the temperature.")

    st.subheader("Crop requirements")
    st.dataframe(pd.DataFrame([
        {"Crop": c.name, "Season": c.season, "Growing days": c.growing_days,
         "Water (mm)": c.water_need, "Fertilizer (kg/acre)": c.fertilizer_need,
         "Average yield (kg/acre)": c.average_yield} for c in crops]),
        hide_index=True, width="stretch")


# ---------------------------------------------------------------- reports
def page_reports(farmer):
    st.header("Profit reports")
    report = Report()
    fields = farmer.fields
    if not fields:
        st.info("Add a field first (Fields page).")
        return
    st.metric("Total profit of all fields", rs(farmer.total_profit))
    show_table(pd.DataFrame([
        {"Field": f.field_id, "Area (acres)": f.area, "Income (Rs)": f.total_income,
         "Expense (Rs)": f.total_expense, "Profit (Rs)": report.calculate_profit(f)}
        for f in fields]), "")

    st.subheader("Profit per crop")
    field = pick_field(farmer, "report_field")
    per_crop = report.profit_per_crop(field)
    if per_crop:
        left, right = st.columns([2, 3])
        left.dataframe(pd.DataFrame({"Crop": list(per_crop), "Profit (Rs)": list(per_crop.values())}),
                       hide_index=True, width="stretch")
        with tempfile.TemporaryDirectory() as folder:
            chart = Path(folder) / "profit.png"
            report.plot_profit_chart(field, save_path=chart)
            right.image(chart.read_bytes())
        st.caption("Fertilizer is bought for the whole field, so its cost is shared equally "
                   "between the crops.")
    else:
        st.caption("This field has no crop data yet.")

    text = report.generate_report(farmer)
    with st.expander("Text report"):
        st.code(text, language=None)
    st.download_button("Download report (.txt)", text, file_name="profit_report.txt", key="report_download")


# ---------------------------------------------------------------- about
def page_about(farmer):
    st.header("About this project")
    st.write("**Smart Farming Assistant: a crop planning and management system.** "
             "Semester project for the Object Oriented Programming course, "
             "Institute of Computing, KUST.")
    st.write("**Team:** Muhammad Farhan and Muhammad Obaid")
    st.subheader("OOP concepts used")
    st.markdown(
        "- **Abstraction:** `Person`, `Crop` and `Expense` are abstract classes.\n"
        "- **Inheritance:** `Farmer` and `AgriExpert` extend `Person`; `Wheat`, `Rice`, `Cotton` "
        "and `Sugarcane` extend `Crop`; three expense classes extend `Expense`.\n"
        "- **Polymorphism:** `calculate_water_need()`, `calculate_cost()` and `get_info()` "
        "behave differently in every subclass.\n"
        "- **Encapsulation:** private attributes with properties (getters and setters).\n"
        "- **Composition and aggregation:** a `Farmer` owns `Field` objects; a `Field` holds "
        "expenses, harvests, crops and fertilizers.\n"
        "- **Exception handling:** `FarmError` with `InvalidInputError`, `WeatherAPIError` and "
        "`DatabaseError`.\n"
        "- **Storage:** SQLite through `DatabaseManager`; weather from the Open-Meteo API.")
    st.caption("This web page, the console menu (main.py) and the tests all use the same classes.")


PAGE_FUNCTIONS = {
    "Dashboard": page_dashboard, "Fields": page_fields, "Expenses & Fertilizer": page_expenses,
    "Harvest": page_harvest, "Irrigation": page_irrigation, "Crop Advisor": page_advisor,
    "Reports": page_reports, "About": page_about,
}


# ---------------------------------------------------------------- main
def main():
    st.set_page_config(page_title="Smart Farming Assistant", page_icon="🌾", layout="wide")
    st.sidebar.title("🌾 Smart Farming Assistant")
    farmer_id = int(st.sidebar.number_input("Farmer number", min_value=1, value=1, step=1,
                                            key="farmer_number"))
    try:
        farmer = current_farmer(farmer_id)
    except FarmError as err:
        st.error(err.message)
        st.stop()

    message = st.session_state.pop("flash", None)
    if message:
        st.success(message)

    if farmer is None:
        page_register(farmer_id)
        sidebar_tools()
        return

    st.sidebar.caption(farmer.get_info())
    page = st.sidebar.radio("Menu", PAGES, key="page")
    try:
        PAGE_FUNCTIONS[page](farmer)
    except FarmError as err:
        st.error(err.message)
    sidebar_tools()


main()
