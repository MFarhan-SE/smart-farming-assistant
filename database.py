"""SQLite storage for farmers, fields, crops, expenses, fertilizers and harvests.

Every save method that stores a part of a field receives the id of its
parent (for example ``save_expense(expense, field_id)``), because the
objects themselves do not know their database ids. Expenses are stored in
one table with an ``expense_type`` column (seed / labour / water), so that
``load_farmer`` can rebuild the right Expense subclass:

    type    quantity    rate            days
    seed    seed_kg     price_per_kg    -
    labour  workers     daily_wage      days
    water   litres      rate_per_litre  -
"""
from contextlib import contextmanager
import datetime as dt
import sqlite3

from crops import Crop, Wheat, Rice, Cotton, Sugarcane, crop_from_row, create_crop
from exception import DatabaseError, InvalidInputError
from expenses import EXPENSE_CLASSES, Expense, SeedExpense, LabourExpense, WaterExpense
from fertilizer import Fertilizer
from field import Field
from harvest import HarvestRecord
from models import Farmer

CROP_COLUMNS = ("name", "season", "growing_days", "water_need", "fertilizer_need",
                "average_yield", "frost_limit_c", "flood_depth_cm",
                "spray_gap_days", "cycle_months")
FIELD_CHILD_TABLES = ("field_crops", "expenses", "fertilizers", "harvests")

SCHEMA = """
CREATE TABLE IF NOT EXISTS crops(
    name TEXT PRIMARY KEY, season TEXT NOT NULL, growing_days INTEGER NOT NULL,
    water_need REAL NOT NULL, fertilizer_need REAL NOT NULL, average_yield REAL NOT NULL,
    frost_limit_c REAL, flood_depth_cm REAL, spray_gap_days INTEGER, cycle_months INTEGER);
CREATE TABLE IF NOT EXISTS farmers(
    farmer_id INTEGER PRIMARY KEY, name TEXT NOT NULL, phone TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS fields(
    field_id INTEGER PRIMARY KEY,
    farmer_id INTEGER NOT NULL REFERENCES farmers(farmer_id),
    area_acres REAL NOT NULL, soil_type TEXT NOT NULL, latitude REAL, longitude REAL);
CREATE TABLE IF NOT EXISTS field_crops(
    field_id INTEGER NOT NULL REFERENCES fields(field_id), crop_name TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS expenses(
    field_id INTEGER NOT NULL REFERENCES fields(field_id),
    expense_type TEXT NOT NULL, date TEXT NOT NULL, description TEXT,
    crop_name TEXT NOT NULL, quantity REAL, rate REAL, days REAL);
CREATE TABLE IF NOT EXISTS fertilizers(
    field_id INTEGER NOT NULL REFERENCES fields(field_id),
    fert_type TEXT NOT NULL, quantity_kg REAL, cost_per_kg REAL);
CREATE TABLE IF NOT EXISTS harvests(
    field_id INTEGER NOT NULL REFERENCES fields(field_id),
    crop_name TEXT NOT NULL, quantity_kg REAL, price_kg REAL, date TEXT NOT NULL);
"""


# ---- helpers that turn objects into rows (and back) ------------------------
def _crop_values(crop):
    extras = {"frost_limit_c": None, "flood_depth_cm": None,
              "spray_gap_days": None, "cycle_months": None}
    if isinstance(crop, Wheat):
        extras["frost_limit_c"] = crop.frost_limit_c
    elif isinstance(crop, Rice):
        extras["flood_depth_cm"] = crop.flood_depth_cm
    elif isinstance(crop, Cotton):
        extras["spray_gap_days"] = crop.spray_gap_days
    elif isinstance(crop, Sugarcane):
        extras["cycle_months"] = crop.cycle_months
    return (crop.name, crop.season, crop.growing_days, crop.water_need,
            crop.fertilizer_need, crop.average_yield,
            extras["frost_limit_c"], extras["flood_depth_cm"],
            extras["spray_gap_days"], extras["cycle_months"])


def _upsert_crop(conn, crop):
    marks = ",".join("?" * len(CROP_COLUMNS))
    conn.execute(f"INSERT OR REPLACE INTO crops VALUES ({marks})", _crop_values(crop))


def _expense_values(expense):
    if isinstance(expense, SeedExpense):
        return expense.seed_kg, expense.price_per_kg, None
    if isinstance(expense, LabourExpense):
        return expense.workers, expense.daily_wage, expense.days
    if isinstance(expense, WaterExpense):
        return expense.litres, expense.rate_per_litre, None
    raise DatabaseError("Unknown expense type.")


def _expense_from_row(kind, date, description, crop, quantity, rate, days):
    if kind not in EXPENSE_CLASSES:
        raise DatabaseError(f"Unknown expense type '{kind}'.")
    if kind == "labour":
        return LabourExpense(date, description, crop, quantity, days, rate)
    return EXPENSE_CLASSES[kind](date, description, crop, quantity, rate)


def _insert_expense(conn, expense, field_id):
    _upsert_crop(conn, expense.crop)
    quantity, rate, days = _expense_values(expense)
    conn.execute("INSERT INTO expenses VALUES (?,?,?,?,?,?,?,?)",
                 (field_id, expense.kind, expense.date.isoformat(), expense.description,
                  expense.crop.name, quantity, rate, days))


def _insert_fertilizer(conn, fert, field_id):
    conn.execute("INSERT INTO fertilizers VALUES (?,?,?,?)",
                 (field_id, fert.fert_type, fert.quantity_kg, fert.cost_per_kg))


def _insert_harvest(conn, record, field_id):
    _upsert_crop(conn, record.crop)
    conn.execute("INSERT INTO harvests VALUES (?,?,?,?,?)",
                 (field_id, record.crop.name, record.quantity_kg,
                  record.price_kg, record.date.isoformat()))


def _replace_field(conn, field, farmer_id):
    """Write the field row and (re)write everything that belongs to it."""
    conn.execute(
        """INSERT INTO fields(field_id, farmer_id, area_acres, soil_type, latitude, longitude)
           VALUES (?,?,?,?,?,?)
           ON CONFLICT(field_id) DO UPDATE SET farmer_id=excluded.farmer_id,
               area_acres=excluded.area_acres, soil_type=excluded.soil_type,
               latitude=excluded.latitude, longitude=excluded.longitude""",
        (field.field_id, farmer_id, field.area, field.soil_type,
         field.latitude, field.longitude))
    for table in FIELD_CHILD_TABLES:
        conn.execute(f"DELETE FROM {table} WHERE field_id=?", (field.field_id,))
    for crop in field.crops:
        _upsert_crop(conn, crop)
        conn.execute("INSERT INTO field_crops VALUES (?,?)", (field.field_id, crop.name))
    for expense in field.expenses:
        _insert_expense(conn, expense, field.field_id)
    for fert in field.fertilizers:
        _insert_fertilizer(conn, fert, field.field_id)
    for record in field.harvests:
        _insert_harvest(conn, record, field.field_id)


def _check(value, expected, label):
    if not isinstance(value, expected):
        raise InvalidInputError(f"Expected a {label} object.")


class DatabaseManager:
    def __init__(self, db_path):
        self.__db_path = str(db_path)
        try:
            self.__connection = sqlite3.connect(self.__db_path)
            self.__connection.execute("PRAGMA foreign_keys = ON")
        except sqlite3.Error as exc:
            raise DatabaseError(f"Cannot open database: {exc}")
        self.create_tables()

    @property
    def db_path(self):
        return self.__db_path

    def __enter__(self):
        return self

    def __exit__(self, *exc_info):
        self.close()

    @contextmanager
    def __transaction(self, action):
        """Commit when the block succeeds, roll back when it fails."""
        try:
            with self.__connection as conn:
                yield conn
        except sqlite3.Error as exc:
            raise DatabaseError(f"Could not {action}: {exc}") from exc

    # ---- tables ------------------------------------------------------------
    def create_tables(self):
        try:
            columns = [row[1] for row in
                       self.__connection.execute("PRAGMA table_info(expenses)")]
            if columns and "expense_type" not in columns:
                self.__connection.close()
                raise DatabaseError("This database file was made by an older version of the "
                                    "program. Delete it (or rename it) and start again.")
            self.__connection.executescript(SCHEMA)
            self.__connection.commit()
        except sqlite3.Error as exc:
            raise DatabaseError(f"Could not create tables: {exc}")

    # ---- saving ------------------------------------------------------------
    def save_farmer(self, farmer):
        """Save the farmer and all of the farmer's fields."""
        _check(farmer, Farmer, "Farmer")
        with self.__transaction("save farmer") as conn:
            conn.execute(
                """INSERT INTO farmers(farmer_id, name, phone) VALUES (?,?,?)
                   ON CONFLICT(farmer_id) DO UPDATE SET name=excluded.name,
                       phone=excluded.phone""",
                (farmer.farmer_id, farmer.name, farmer.phone))
            for field in farmer.fields:
                _replace_field(conn, field, farmer.farmer_id)

    def save_field(self, field, farmer_id):
        """Save one field with everything it holds. The farmer must be saved first."""
        _check(field, Field, "Field")
        with self.__transaction("save field") as conn:
            _replace_field(conn, field, farmer_id)

    def save_expense(self, expense, field_id):
        """Add one expense row. (save_field re-writes all rows of a field.)"""
        _check(expense, Expense, "Expense")
        with self.__transaction("save expense") as conn:
            _insert_expense(conn, expense, field_id)

    def save_harvest(self, record, field_id):
        """Add one harvest row."""
        _check(record, HarvestRecord, "HarvestRecord")
        with self.__transaction("save harvest") as conn:
            _insert_harvest(conn, record, field_id)

    def save_fertilizer(self, fert, field_id):
        """Add one fertilizer row."""
        _check(fert, Fertilizer, "Fertilizer")
        with self.__transaction("save fertilizer") as conn:
            _insert_fertilizer(conn, fert, field_id)

    def save_crop(self, crop):
        """Store the crop's requirements (insert or update by crop name)."""
        _check(crop, Crop, "Crop")
        with self.__transaction("save crop") as conn:
            _upsert_crop(conn, crop)

    # ---- loading -----------------------------------------------------------
    def farmer_exists(self, farmer_id):
        try:
            row = self.__connection.execute("SELECT 1 FROM farmers WHERE farmer_id=?",
                                            (farmer_id,)).fetchone()
        except sqlite3.Error as exc:
            raise DatabaseError(f"Could not look up farmer: {exc}")
        return row is not None

    def __crop_rows(self):
        cursor = self.__connection.execute(f"SELECT {','.join(CROP_COLUMNS)} FROM crops")
        return {row[0]: dict(zip(CROP_COLUMNS, row)) for row in cursor.fetchall()}

    def load_crops(self):
        """All crops stored in the database."""
        try:
            return [crop_from_row(row) for row in self.__crop_rows().values()]
        except (sqlite3.Error, InvalidInputError) as exc:
            raise DatabaseError(f"Could not load crops: {exc}")

    def load_fertilizers(self, field_id=None):
        """Fertilizers of one field, or of all fields when no id is given."""
        sql = "SELECT fert_type, quantity_kg, cost_per_kg FROM fertilizers"
        args = ()
        if field_id is not None:
            sql, args = sql + " WHERE field_id=?", (field_id,)
        try:
            return [Fertilizer(*row) for row in self.__connection.execute(sql, args)]
        except (sqlite3.Error, InvalidInputError) as exc:
            raise DatabaseError(f"Could not load fertilizers: {exc}")

    def load_farmer(self, farmer_id):
        """Rebuild a farmer with all fields, crops, expenses, fertilizers and harvests."""
        c = self.__connection
        try:
            row = c.execute("SELECT name, phone FROM farmers WHERE farmer_id=?",
                            (farmer_id,)).fetchone()
            if row is None:
                raise DatabaseError(f"No farmer with id {farmer_id}.")
            farmer = Farmer(row[0], row[1], farmer_id)
            crop_rows = self.__crop_rows()
            field_rows = c.execute(
                "SELECT field_id, area_acres, soil_type, latitude, longitude "
                "FROM fields WHERE farmer_id=? ORDER BY field_id", (farmer_id,)).fetchall()
            for fid, area, soil, lat, lon in field_rows:
                field = Field(fid, area, soil)
                if lat is not None and lon is not None:
                    field.set_location(lat, lon)
                crops = {}          # one Crop object per name inside this field

                def crop_named(name):
                    if name not in crops:
                        crops[name] = (crop_from_row(crop_rows[name]) if name in crop_rows
                                       else create_crop(name))
                    return crops[name]

                for (name,) in c.execute("SELECT crop_name FROM field_crops WHERE field_id=?",
                                         (fid,)).fetchall():
                    field.add_crop(crop_named(name))
                for kind, d, desc, crop_name, qty, rate, days in c.execute(
                        "SELECT expense_type, date, description, crop_name, quantity, rate, days "
                        "FROM expenses WHERE field_id=?", (fid,)).fetchall():
                    field.add_expense(_expense_from_row(
                        kind, dt.date.fromisoformat(d), desc, crop_named(crop_name),
                        qty, rate, days))
                for fert in self.load_fertilizers(fid):
                    field.add_fertilizer(fert)
                for crop_name, qty, price, d in c.execute(
                        "SELECT crop_name, quantity_kg, price_kg, date FROM harvests "
                        "WHERE field_id=?", (fid,)).fetchall():
                    field.add_harvest(HarvestRecord(
                        crop_named(crop_name), qty, price, dt.date.fromisoformat(d)))
                farmer.add_field(field)
            return farmer
        except (sqlite3.Error, ValueError, InvalidInputError) as exc:
            raise DatabaseError(f"Could not load farmer: {exc}")

    def close(self):
        self.__connection.close()
