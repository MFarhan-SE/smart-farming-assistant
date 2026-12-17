"""Console menu of the Smart Farming Assistant."""
import datetime as dt
from pathlib import Path

from crops import CROP_CLASSES, create_crop
from database import DatabaseManager
from exception import FarmError, InvalidInputError, WeatherAPIError
from expenses import SeedExpense, LabourExpense, WaterExpense
from fertilizer import Fertilizer
from field import Field
from harvest import HarvestRecord
from irrigation import IrrigationSchedule
from models import AgriExpert, Farmer
from recommender import CropRecommender
from report import Report
from weather import Weather
from crops import load_crops_from_csv

DEFAULT_LOCATION = (31.52, 74.36)          # Lahore, used when a field has no location
SAMPLE_WEATHER_CSV = Path(__file__).resolve().parent / "data" / "sample_weather.csv"


class Menu:
    def __init__(self, db: DatabaseManager, farmer: Farmer):
        self.__db = db
        self.__farmer = farmer
        self.__report = Report()
        self.__expert = AgriExpert("Agri Expert", "0300-0000000", "General crops")
        self.__actions = {
            "1": self.__add_field, "2": self.__add_crop, "3": self.__add_expense,
            "4": self.__add_fertilizer, "5": self.__add_harvest, "6": self.__show_report,
            "7": self.__show_chart, "8": self.__recommend, "9": self.__irrigation,
            "10": self.__ask_expert, "11": self.__save,
        }

    def show_main_menu(self):
        print("\n===== Smart Farming Assistant =====")
        print("1. Add field")
        print("2. Add crop to a field")
        print("3. Add expense to a field")
        print("4. Add fertilizer to a field")
        print("5. Add harvest record")
        print("6. Show profit report")
        print("7. Show profit chart")
        print("8. Recommend a crop")
        print("9. Irrigation schedule")
        print("10. Ask the agri expert")
        print("11. Save to database")
        print("0. Exit")

    def run(self):
        while True:
            self.show_main_menu()
            choice = input("Choose: ").strip()
            try:
                if choice == "0":
                    if input("Save before exit? (y/n): ").strip().lower() == "y":
                        self.__save()
                    self.__db.close()
                    print("Goodbye!")
                    return
                action = self.__actions.get(choice)
                if action is None:
                    print("Invalid choice.")
                else:
                    action()
            except FarmError as err:
                print("Error:", err.message)

    # ---- small input helpers ------------------------------------------------
    @staticmethod
    def __number(prompt):
        try:
            return float(input(prompt))
        except ValueError:
            raise InvalidInputError("Please enter a valid number.")

    @staticmethod
    def __whole_number(prompt):
        try:
            return int(input(prompt))
        except ValueError:
            raise InvalidInputError("Please enter a whole number.")

    def __pick_field(self):
        fields = self.__farmer.fields
        if not fields:
            raise InvalidInputError("Add a field first.")
        for f in fields:
            print(f"  Field {f.field_id}: {f.area} acres, {f.soil_type}")
        wanted = self.__whole_number("Field id: ")
        for f in fields:
            if f.field_id == wanted:
                return f
        raise InvalidInputError("No such field.")

    def __pick_crop(self, field):
        crops = field.crops
        if not crops:
            raise InvalidInputError("Add a crop to this field first.")
        for i, c in enumerate(crops, 1):
            print(f"  {i}. {c.name}")
        number = self.__whole_number("Crop number: ")
        if not 1 <= number <= len(crops):
            raise InvalidInputError("No such crop.")
        return crops[number - 1]

    # ---- menu actions -------------------------------------------------------
    def __add_field(self):
        fields = self.__farmer.fields
        field_id = max((f.field_id for f in fields), default=0) + 1
        field = Field(field_id, self.__number("Area (acres): "), input("Soil type: "))
        lat = input("Latitude (Enter to skip): ").strip()
        if lat:
            field.set_location(lat, input("Longitude: "))
        self.__farmer.add_field(field)
        print(f"Field {field_id} added.")

    def __add_crop(self):
        field = self.__pick_field()
        name = input(f"Crop {list(CROP_CLASSES)}: ").strip()
        field.add_crop(create_crop(name))
        print("Crop added.")

    def __add_expense(self):
        field = self.__pick_field()
        crop = self.__pick_crop(field)
        kind = input("Type (seed/labour/water): ").strip().lower()
        if kind not in ("seed", "labour", "water"):
            raise InvalidInputError("Unknown expense type.")
        desc = input("Description: ")
        today = dt.date.today()
        if kind == "seed":
            expense = SeedExpense(today, desc, crop, self.__number("Seed kg: "),
                                  self.__number("Price per kg (Rs): "))
        elif kind == "labour":
            expense = LabourExpense(today, desc, crop, self.__whole_number("Workers: "),
                                    self.__whole_number("Days: "),
                                    self.__number("Daily wage (Rs): "))
        else:
            expense = WaterExpense(today, desc, crop, self.__number("Litres: "),
                                   self.__number("Rate per litre (Rs): "))
        field.add_expense(expense)
        print(f"Expense added: Rs {expense.calculate_cost():,.2f}")

    def __add_fertilizer(self):
        field = self.__pick_field()
        fert = Fertilizer(input("Fertilizer type (e.g. Urea): "),
                          self.__number("Quantity (kg): "),
                          self.__number("Cost per kg (Rs): "))
        fert.apply(field)
        print(f"Fertilizer added: Rs {fert.total_cost:,.2f}")

    def __add_harvest(self):
        field = self.__pick_field()
        crop = self.__pick_crop(field)
        field.add_harvest(HarvestRecord(crop, self.__number("Quantity (kg): "),
                                        self.__number("Price per kg (Rs): "), dt.date.today()))
        print("Harvest recorded.")

    def __show_report(self):
        print(self.__report.generate_report(self.__farmer))

    def __show_chart(self):
        self.__report.plot_profit_chart(self.__pick_field())

    def __recommend(self):
        season = input("Season (Rabi/Kharif): ").strip().title()
        forecast = self.__get_forecast(self.__first_field())
        recommender = CropRecommender(load_crops_from_csv())
        print("Recommended crop:", recommender.recommend(season, forecast).name)

    def __irrigation(self):
        field = self.__pick_field()
        crop = self.__pick_crop(field)
        schedule = IrrigationSchedule(field, crop)
        for entry in schedule.create_schedule(self.__get_forecast(field)):
            print(f"  {entry['date']}  {entry['action']:<22} {entry['litres']:>14,.0f} L")

    def __ask_expert(self):
        season = input("Season (Rabi/Kharif): ").strip().title()
        forecast = self.__get_forecast(self.__first_field())
        print(self.__expert.advise_crop(season, forecast))

    def __save(self):
        self.__db.save_farmer(self.__farmer)
        print("Saved.")

    # ---- weather ---------------------------------------------------------------
    def __first_field(self):
        fields = self.__farmer.fields
        located = [f for f in fields if f.latitude is not None]
        return (located or fields or [None])[0]

    @staticmethod
    def __get_forecast(field=None):
        lat, lon = ((field.latitude, field.longitude)
                    if field is not None and field.latitude is not None else DEFAULT_LOCATION)
        try:
            return Weather.fetch_forecast(lat, lon)
        except WeatherAPIError as err:
            print("Weather API unavailable:", err.message)
            path = input(f"Path to weather CSV (Enter for {SAMPLE_WEATHER_CSV.name}): ").strip()
            return Weather.load_from_csv(path or SAMPLE_WEATHER_CSV)
