from abc import ABC, abstractmethod
from exception import InvalidInputError,WeatherAPIError,DatabaseError
from crops import Crop,Wheat,Rice,Cotton,Sugarcane,CROP_CLASSES
import csv
import sqlite3
import datetime as dt
import requests

class Person(ABC):
    """Abstract base class for Farmer and AgriExpert."""

    def __init__(self,name,phone):
        self.__name = ""
        self.__phone = ""
        self.name = name
        self.phone = phone

    @property
    def name(self):
        return self.__name

    @name.setter
    def name(self,name):
        if not isinstance(name, str) or not name.strip():
            raise InvalidInputError("Name cannot be empty.")
        self.__name = name.strip()

    @property
    def phone(self):
        return self.__phone

    @phone.setter
    def phone(self,phone):
        if not phone.replace("-", "").replace("+", "").isdigit():
            raise InvalidInputError("Phone must contain only digits, '+' or '-'.")
        self.__phone = phone

    @abstractmethod
    def get_info(self):
        pass




class Farmer(Person):
    def __init__(self,name,phone,farmer_id):
        super().__init__(name,phone)
        self.__farmer_id = int(farmer_id)
        self.__fields: list[Field] = []

    @property
    def farmer_id(self):
        return self.__farmer_id

    @property
    def fields(self):
        return list(self.__fields)

    def add_field(self, field: "Field"):
        if not isinstance(field, Field):
            raise InvalidInputError("Only a Field object can be added.")
        self.__fields.append(field)
    
    @property
    def total_profit(self):
        return sum(f.total_income - f.total_expense for f in self.__fields)

    def get_info(self):
        return (f"Farmer #{self.__farmer_id}: {self.name} "
                f"({self.phone}), fields: {len(self.__fields)}")



class AgriExpert(Person):
    def __init__(self,name,phone,specialization):
        super().__init__(name,phone)
        self.__specialization = ""
        self.specialzation = specialization

    @property
    def specialization(self):
        return self.__specilization

    @specialization.setter
    def specialization(self,value):
        if not isinstance(value, str) or not value.strip():
            raise InvalidInputError("Specialization cannot be empty.")
        self.__specialization = value.strip()

    def advise_crop(self, season, weather):
        """Uses a CropRecommender to give a short piece of advice."""
        from recommender import CropRecommender
        recommender = CropRecommender([Wheat(), Rice(), Cotton(), Sugarcane()])
        best = recommender.recommend(season, weather)
        return (f"{self.name} ({self.__specialization}) advises growing "
                f"{best.name} this {season} season.")

    def get_info(self):
        return (f"Agri Expert: {self.name} ({self.phone}), "
                f"specialization: {self.__specialization}")




class Field:
    def __init__(self, field_id, area_acres, soil_type):
        self.__field_id = int(field_id)
        self.__area_acres = 0.0
        self.__soil_type = soil_type
        self.__crops: list[Crop] = []                    # aggregation
        self.__expenses: list[Expense] = []              # composition
        self.__fertilizers: list[Fertilizer] = []        # aggregation
        self.__harvests: list[HarvestRecord] = []        # composition
        self.area = area_acres

    @property
    def field_id(self):
        return self.__field_id

    @property
    def soil_type(self):
        return self.__soil_type

    @property
    def area(self):
        return self.__area_acres

    @area.setter
    def area(self, area):
        if float(area) <= 0:
            raise InvalidInputError("Area must be greater than zero.")
        self.__area_acres = float(area)

    @property
    def crops(self):
        return list(self.__crops)

    @property
    def expenses(self):
        return list(self.__expenses)

    @property
    def fertilizers(self):
        return list(self.__fertilizers)

    @property
    def harvests(self):
        return list(self.__harvests)

    def add_crop(self, crop: Crop):
        self.__crops.append(crop)

    def add_expense(self, expense: Expense):
        self.__expenses.append(expense)

    def add_fertilizer(self, fertilizer: Fertilizer):
        self.__fertilizers.append(fertilizer)

    def add_harvest(self, record: HarvestRecord):
        self.__harvests.append(record)

    @property
    def total_expense(self):
        return (sum(e.calculate_cost() for e in self.__expenses)
                + sum(f.total_cost for f in self.__fertilizers))

    @property
    def total_income(self):
        return sum(h.income for h in self.__harvests)



    
class Expense(ABC):
    """Abstract base class for all expenses."""

    def __init__(self, amount, date, description):
        self.__amount = 0.0
        self.__date = date
        self.__description = description
        self.amount = amount

    @property
    def amount(self):
        return self.__amount

    @amount.setter
    def amount(self, amount):
        if float(amount) < 0:
            raise InvalidInputError("Amount cannot be negative.")
        self.__amount = float(amount)

    @property
    def date(self):
        return self.__date

    @property
    def description(self):
        return self.__description

    @abstractmethod
    def calculate_cost(self):
        pass


class SeedExpense(Expense):
    def __init__(self, amount, date, desc, kg, price):
        super().__init__(amount, date, desc)
        self.__seed_kg = float(kg)
        self.__price_per_kg = float(price)

    @property
    def seed_kg(self):
        return self.__seed_kg

    @property
    def price_per_kg(self):
        return self.__price_per_kg

    def calculate_cost(self):
        return self.__seed_kg * self.__price_per_kg


class LabourExpense(Expense):
    def __init__(self, amount, date, desc, workers, days):
        super().__init__(amount, date, desc)
        self.__workers = int(workers)
        self.__days = int(days)
        total_days = self.__workers * self.__days  # daily wage is worked out from the total amount paid
        self.__daily_wage = (float(amount) / total_days) if total_days else 0.0

    @property
    def workers(self):
        return self.__workers

    @property
    def days(self):
        return self.__days

    @property
    def daily_wage(self):
        return self.__daily_wage

    def calculate_cost(self):
        return self.__workers * self.__days * self.__daily_wage


class WaterExpense(Expense):
    def __init__(self, amount, date, desc, litres, rate):
        super().__init__(amount, date, desc)
        self.__litres = float(litres)
        self.__rate_per_litre = float(rate)

    @property
    def litres(self):
        return self.__litres

    @property
    def rate_per_litre(self):
        return self.__rate_per_litre

    def calculate_cost(self):
        return self.__litres * self.__rate_per_litre



class Fertilizer:
    def __init__(self, fert_type, quantity_kg, cost):
        if float(quantity_kg) < 0 or float(cost) < 0:
            raise InvalidInputError("Quantity and cost cannot be negative.")
        self.__fert_type = fert_type
        self.__quantity_kg = float(quantity_kg)
        self.__cost_per_kg = float(cost)

    @property
    def fert_type(self):
        return self.__fert_type

    @property
    def quantity_kg(self):
        return self.__quantity_kg

    @property
    def cost_per_kg(self):
        return self.__cost_per_kg

    @property
    def total_cost(self):
        return self.__quantity_kg * self.__cost_per_kg

    def apply(self, field: "Field"):
        field.add_fertilizer(self)


class HarvestRecord:
    def __init__(self, crop: Crop, quantity_kg, price_kg, date):
        if float(quantity_kg) < 0 or float(price_kg) < 0:
            raise InvalidInputError("Quantity and price cannot be negative.")
        self.__crop = crop
        self.__quantity_kg = float(quantity_kg)
        self.__price_kg = float(price_kg)
        self.__date = date

    @property
    def crop(self):
        return self.__crop

    @property
    def quantity_kg(self):
        return self.__quantity_kg

    @property
    def price_kg(self):
        return self.__price_kg

    @property
    def date(self):
        return self.__date

    @property
    def income(self):
        return self.__quantity_kg * self.__price_kg



class Weather:
    def __init__(self, date, rain_mm, temp_c):
        self.__date = date
        self.__rain_mm = float(rain_mm)
        self.__temp_c = float(temp_c)

    @property
    def date(self):
        return self.__date

    @property
    def rain_mm(self):
        return self.__rain_mm

    @property
    def temp_c(self):
        return self.__temp_c

    @staticmethod
    def fetch_forecast(lat, lon):
        """7-day forecast from the free Open-Meteo API."""
        try:
            import requests
            url = "https://api.open-meteo.com/v1/forecast"
            params = {"latitude": lat, "longitude": lon,
                      "daily": "temperature_2m_mean,precipitation_sum",
                      "timezone": "auto"}
            resp = requests.get(url, params=params, timeout=10)
            resp.raise_for_status()
            daily = resp.json()["daily"]
            return [Weather(dt.date.fromisoformat(d), r or 0, t)
                    for d, r, t in zip(daily["time"], daily["precipitation_sum"],
                                       daily["temperature_2m_mean"])]
        except Exception as exc:       # network, HTTP, JSON, missing key ...
            raise WeatherAPIError(f"Could not fetch forecast: {exc}")

    @staticmethod
    def load_from_csv(path):
        """Offline fallback. CSV columns: date,rain_mm,temp_c"""
        try:
            with open(path, newline="", encoding="utf-8") as f:
                return [Weather(dt.date.fromisoformat(r["date"]), r["rain_mm"], r["temp_c"])
                        for r in csv.DictReader(f)]
        except (OSError, KeyError, ValueError) as exc:
            raise WeatherAPIError(f"Could not read weather CSV: {exc}")

    def will_rain(self):
        return self.__rain_mm >= 2.0




class IrrigationSchedule:
    def __init__(self, field: Field, crop: Crop):
        self.__field = field
        self.__crop = crop
        self.__entries: list[dict] = []

    @property
    def entries(self):
        return list(self.__entries)

    def should_skip(self, weather: Weather):
        return weather.will_rain()

    def create_schedule(self, forecast: list[Weather]):
        """One entry per forecast day: irrigate, or skip when rain is expected."""
        total = self.__crop.calculate_water_need(self.__field.area)
        per_irrigation = total / max(self.__crop.growing_days / 7, 1)   # ~ once a week
        self.__entries = []
        for w in forecast:
            skip = self.should_skip(w)
            self.__entries.append({
                "date": w.date,
                "action": "SKIP (rain expected)" if skip else "IRRIGATE",
                "litres": 0.0 if skip else round(per_irrigation, 1),
            })
        return list(self.__entries)




class Report:
    def calculate_profit(self, field: Field):
        return field.total_income - field.total_expense

    def profit_per_crop(self, field: Field):
        """Income per crop minus an equal share of the field's expenses."""
        income: dict[str, float] = {}
        for h in field.harvests:
            income[h.crop.name] = income.get(h.crop.name, 0.0) + h.income
        for c in field.crops:
            income.setdefault(c.name, 0.0)
        if not income:
            return {}
        share = field.total_expense / len(income)
        return {name: inc - share for name, inc in income.items()}

    def generate_report(self, farmer: Farmer):
        lines = [f"PROFIT REPORT - {farmer.name}", "=" * 40]
        for f in farmer.fields:
            lines.append(f"Field {f.field_id} ({f.area} acres, {f.soil_type})")
            lines.append(f"  Income : Rs {f.total_income:,.2f}")
            lines.append(f"  Expense: Rs {f.total_expense:,.2f}")
            lines.append(f"  Profit : Rs {self.calculate_profit(f):,.2f}")
            for name, p in self.profit_per_crop(f).items():
                lines.append(f"    - {name}: Rs {p:,.2f}")
        lines.append("=" * 40)
        lines.append(f"TOTAL PROFIT: Rs {farmer.total_profit:,.2f}")
        return "\n".join(lines)

    def plot_profit_chart(self, field: Field):
        import matplotlib.pyplot as plt          # optional dependency
        data = self.profit_per_crop(field)
        if not data:
            raise InvalidInputError("No data to plot for this field.")
        plt.bar(list(data.keys()), list(data.values()))
        plt.title(f"Profit per crop - Field {field.field_id}")
        plt.ylabel("Profit (Rs)")
        plt.show()



class DatabaseManager:
    def __init__(self, db_path):
        self.__db_path = db_path
        try:
            self.__connection = sqlite3.connect(db_path)
        except sqlite3.Error as exc:
            raise DatabaseError(f"Cannot open database: {exc}")
        self.create_tables()

    @property
    def db_path(self):
        return self.__db_path

    def create_tables(self):
        try:
            self.__connection.executescript("""
                CREATE TABLE IF NOT EXISTS farmers(
                    farmer_id INTEGER PRIMARY KEY, name TEXT, phone TEXT);
                CREATE TABLE IF NOT EXISTS fields(
                    field_id INTEGER PRIMARY KEY, farmer_id INTEGER,
                    area_acres REAL, soil_type TEXT);
                CREATE TABLE IF NOT EXISTS field_crops(
                    field_id INTEGER, crop_name TEXT);
                CREATE TABLE IF NOT EXISTS expenses(
                    field_id INTEGER, kind TEXT, amount REAL, date TEXT,
                    description TEXT, a REAL, b REAL);
                CREATE TABLE IF NOT EXISTS fertilizers(
                    field_id INTEGER, fert_type TEXT, quantity_kg REAL, cost_per_kg REAL);
                CREATE TABLE IF NOT EXISTS harvests(
                    field_id INTEGER, crop_name TEXT, quantity_kg REAL,
                    price_kg REAL, date TEXT);
            """)
            self.__connection.commit()
        except sqlite3.Error as exc:
            raise DatabaseError(f"Could not create tables: {exc}")

    def save_farmer(self, farmer: Farmer):
        try:
            self.__connection.execute(
                "INSERT OR REPLACE INTO farmers VALUES (?,?,?)",
                (farmer.farmer_id, farmer.name, farmer.phone))
            self.__connection.commit()
        except sqlite3.Error as exc:
            raise DatabaseError(f"Could not save farmer: {exc}")
        for f in farmer.fields:
            self.save_field(f, farmer.farmer_id)

    def save_field(self, field: Field, farmer_id=None):
        fid = field.field_id
        c = self.__connection
        try:
            c.execute("INSERT OR REPLACE INTO fields VALUES (?,?,?,?)",
                      (fid, farmer_id, field.area, field.soil_type))
            for table in ("field_crops", "expenses", "fertilizers", "harvests"):
                c.execute(f"DELETE FROM {table} WHERE field_id=?", (fid,))
            for crop in field.crops:
                c.execute("INSERT INTO field_crops VALUES (?,?)", (fid, crop.name))
            for e in field.expenses:
                kind, a, b = self.__expense_extras(e)
                c.execute("INSERT INTO expenses VALUES (?,?,?,?,?,?,?)",
                          (fid, kind, e.amount, e.date.isoformat(), e.description, a, b))
            for fert in field.fertilizers:
                c.execute("INSERT INTO fertilizers VALUES (?,?,?,?)",
                          (fid, fert.fert_type, fert.quantity_kg, fert.cost_per_kg))
            for h in field.harvests:
                self.save_harvest(h, fid, commit=False)
            c.commit()
        except sqlite3.Error as exc:
            raise DatabaseError(f"Could not save field: {exc}")

    def save_harvest(self, record: HarvestRecord, field_id=None, commit=True):
        try:
            self.__connection.execute(
                "INSERT INTO harvests VALUES (?,?,?,?,?)",
                (field_id, record.crop.name, record.quantity_kg,
                 record.price_kg, record.date.isoformat()))
            if commit:
                self.__connection.commit()
        except sqlite3.Error as exc:
            raise DatabaseError(f"Could not save harvest: {exc}")

    def load_farmer(self, farmer_id):
        c = self.__connection
        try:
            row = c.execute("SELECT name, phone FROM farmers WHERE farmer_id=?",
                            (farmer_id,)).fetchone()
            if row is None:
                raise DatabaseError(f"No farmer with id {farmer_id}.")
            farmer = Farmer(row[0], row[1], farmer_id)
            for fid, area, soil in c.execute(
                    "SELECT field_id, area_acres, soil_type FROM fields WHERE farmer_id=?",
                    (farmer_id,)).fetchall():
                field = Field(fid, area, soil)
                for (name,) in c.execute("SELECT crop_name FROM field_crops WHERE field_id=?", (fid,)):
                    field.add_crop(CROP_CLASSES[name]())
                for kind, amt, d, desc, a, b in c.execute(
                        "SELECT kind, amount, date, description, a, b FROM expenses WHERE field_id=?",
                        (fid,)):
                    field.add_expense(self.__build_expense(kind, amt, dt.date.fromisoformat(d), desc, a, b))
                for t, q, cost in c.execute(
                        "SELECT fert_type, quantity_kg, cost_per_kg FROM fertilizers WHERE field_id=?", (fid,)):
                    field.add_fertilizer(Fertilizer(t, q, cost))
                for name, q, p, d in c.execute(
                        "SELECT crop_name, quantity_kg, price_kg, date FROM harvests WHERE field_id=?", (fid,)):
                    field.add_harvest(HarvestRecord(CROP_CLASSES[name](), q, p, dt.date.fromisoformat(d)))
                farmer.add_field(field)
            return farmer
        except sqlite3.Error as exc:
            raise DatabaseError(f"Could not load farmer: {exc}")

    def close(self):
        self.__connection.close()

    # ---- helpers to turn expense objects into rows and back ----------
    @staticmethod
    def __expense_extras(e: Expense):
        if isinstance(e, SeedExpense):
            return "seed", e.seed_kg, e.price_per_kg
        if isinstance(e, LabourExpense):
            return "labour", e.workers, e.days
        if isinstance(e, WaterExpense):
            return "water", e.litres, e.rate_per_litre
        raise DatabaseError("Unknown expense type.")

    @staticmethod
    def __build_expense(kind, amount, date, desc, a, b):
        if kind == "seed":
            return SeedExpense(amount, date, desc, a, b)
        if kind == "labour":
            return LabourExpense(amount, date, desc, a, b)
        if kind == "water":
            return WaterExpense(amount, date, desc, a, b)
        raise DatabaseError(f"Unknown expense kind '{kind}'.")

