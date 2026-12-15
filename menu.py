import csv
from models import Farmer,Report,SeedExpense,LabourExpense,WaterExpense,HarvestRecord,IrrigationSchedule,Weather,DatabaseManager
from exception import FarmError,InvalidInputError,DatabaseError,WeatherAPIError
from crops import Wheat,Rice,Cotton,Sugarcane
from field import Field
import datetime as dt
from recommender import CropRecommender
from crops import CROP_CLASSES


class Menu:
    def __init__(self, db: DatabaseManager, farmer: Farmer):
        self.__db = db
        self.__farmer = farmer
        self.__report = Report()

    def show_main_menu(self):
        print("\n===== Smart Farming Assistant =====")
        print("1. Add field")
        print("2. Add crop to a field")
        print("3. Add expense to a field")
        print("4. Add harvest record")
        print("5. Show profit report")
        print("6. Recommend a crop")
        print("7. Irrigation schedule")
        print("8. Save to database")
        print("0. Exit")

    def run(self):
        while True:
            self.show_main_menu()
            choice = input("Choose: ").strip()
            try:
                if choice == "0":
                    self.__db.close()
                    print("Goodbye!")
                    return
                self.__handle(choice)
            except FarmError as err:
                print("Error:", err.message)
            except ValueError:
                print("Error: please enter a valid number.")

    def __pick_field(self):
        fields = self.__farmer.fields
        if not fields:
            raise InvalidInputError("Add a field first.")
        for f in fields:
            print(f"  Field {f.field_id}: {f.area} acres, {f.soil_type}")
        wanted = int(input("Field id: "))
        for f in fields:
            if f.field_id == wanted:
                return f
        raise InvalidInputError("No such field.")

    def __handle(self, choice: str):
        if choice == "1":
            fid = len(self.__farmer.fields) + 1
            self.__farmer.add_field(Field(fid, float(input("Area (acres): ")), input("Soil type: ")))
            print("Field added.")
        elif choice == "2":
            field = self.__pick_field()
            name = input(f"Crop {list(CROP_CLASSES)}: ").strip().title()
            if name not in CROP_CLASSES:
                raise InvalidInputError("Unknown crop.")
            field.add_crop(CROP_CLASSES[name]())
            print("Crop added.")
        elif choice == "3":
            field = self.__pick_field()
            kind = input("Type (seed/labour/water): ").strip().lower()
            amount = float(input("Total amount (Rs): "))
            desc = input("Description: ")
            today = dt.date.today()
            if kind == "seed":
                kg = float(input("Seed kg: "))
                e = SeedExpense(amount, today, desc, kg, amount / kg if kg else 0)
            elif kind == "labour":
                e = LabourExpense(amount, today, desc, int(input("Workers: ")), int(input("Days: ")))
            elif kind == "water":
                litres = float(input("Litres: "))
                e = WaterExpense(amount, today, desc, litres, amount / litres if litres else 0)
            else:
                raise InvalidInputError("Unknown expense type.")
            field.add_expense(e)
            print("Expense added.")
        elif choice == "4":
            field = self.__pick_field()
            crops = field.crops
            if not crops:
                raise InvalidInputError("Add a crop to this field first.")
            for i, c in enumerate(crops, 1):
                print(f"  {i}. {c.name}")
            crop = crops[int(input("Crop number: ")) - 1]
            field.add_harvest(HarvestRecord(crop, float(input("Quantity (kg): ")),
                                            float(input("Price per kg: ")), dt.date.today()))
            print("Harvest recorded.")
        elif choice == "5":
            print(self.__report.generate_report(self.__farmer))
        elif choice == "6":
            season = input("Season (Rabi/Kharif): ").strip().title()
            forecast = self.__get_forecast()
            rec = CropRecommender([Wheat(), Rice(), Cotton(), Sugarcane()])
            print("Recommended crop:", rec.recommend(season, forecast).name)
        elif choice == "7":
            field = self.__pick_field()
            if not field.crops:
                raise InvalidInputError("Add a crop to this field first.")
            schedule = IrrigationSchedule(field, field.crops[0])
            for entry in schedule.create_schedule(self.__get_forecast()):
                print(f"  {entry['date']}  {entry['action']:<22} {entry['litres']:>14,.0f} L")
        elif choice == "8":
            self.__db.save_farmer(self.__farmer)
            print("Saved.")
        else:
            print("Invalid choice.")

    @staticmethod
    def __get_forecast():
        try:
            return Weather.fetch_forecast(31.52, 74.36)      # Lahore
        except WeatherAPIError as err:
            print("Weather API unavailable:", err.message)
            return Weather.load_from_csv(input("Path to weather CSV: "))
