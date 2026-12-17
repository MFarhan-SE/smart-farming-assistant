import datetime as dt
import sqlite3

import pytest

from database import DatabaseManager
from exception import DatabaseError, InvalidInputError
from expenses import LabourExpense, SeedExpense, WaterExpense
from fertilizer import Fertilizer
from field import Field
from harvest import HarvestRecord
from models import Farmer

TODAY = dt.date(2026, 12, 15)


@pytest.fixture
def db(tmp_path):
    database = DatabaseManager(tmp_path / "test.db")
    yield database
    try:
        database.close()
    except sqlite3.Error:
        pass


def test_round_trip_keeps_everything(db, farmer, tmp_path):
    db.save_farmer(farmer)
    db.close()
    loaded = DatabaseManager(tmp_path / "test.db").load_farmer(1)
    assert (loaded.name, loaded.phone, loaded.farmer_id) == ("Ali Khan", "0300-1234567", 1)
    field = loaded.fields[0]
    assert (field.area, field.soil_type) == (5, "loam")
    assert (field.latitude, field.longitude) == (31.52, 74.36)
    assert [c.name for c in field.crops] == ["Wheat", "Rice"]
    assert field.total_expense == 12000 and field.total_income == 70000
    assert loaded.total_profit == 58000


def test_expense_subclasses_are_rebuilt(db, farmer):
    db.save_farmer(farmer)
    loaded = db.load_farmer(1).fields[0]
    kinds = {type(e) for e in loaded.expenses}
    assert kinds == {SeedExpense, LabourExpense, WaterExpense}
    labour = next(e for e in loaded.expenses if isinstance(e, LabourExpense))
    assert (labour.workers, labour.days, labour.daily_wage) == (3, 5, 600)
    assert labour.crop.name == "Rice" and labour.date == TODAY


def test_crop_objects_keep_their_type_and_data(db, farmer):
    db.save_farmer(farmer)
    wheat = db.load_farmer(1).fields[0].crops[0]
    assert type(wheat).__name__ == "Wheat" and wheat.frost_limit_c == 2


def test_saving_twice_does_not_duplicate_rows(db, farmer):
    db.save_farmer(farmer)
    db.save_farmer(farmer)
    field = db.load_farmer(1).fields[0]
    assert len(field.expenses) == 3 and len(field.harvests) == 2 and len(field.fertilizers) == 1


def test_save_field_with_a_parent_id(db, farmer):
    db.save_farmer(Farmer("Ali Khan", "0300-1234567", 1))
    db.save_field(farmer.fields[0], 1)
    assert len(db.load_farmer(1).fields) == 1


def test_save_single_parts_with_a_field_id(db, farmer, wheat):
    db.save_farmer(Farmer("Ali Khan", "0300-1234567", 1))
    db.save_field(Field(1, 2, "loam"), 1)
    db.save_expense(SeedExpense(TODAY, "seed", wheat, 2, 100), 1)
    db.save_harvest(HarvestRecord(wheat, 100, 10, TODAY), 1)
    db.save_fertilizer(Fertilizer("Urea", 5, 10), 1)
    field = db.load_farmer(1).fields[0]
    assert (field.total_expense, field.total_income) == (250, 1000)
    assert len(db.load_fertilizers(1)) == 1 and len(db.load_fertilizers()) == 1


def test_saving_a_part_for_a_missing_field_fails(db, wheat):
    with pytest.raises(DatabaseError):
        db.save_expense(SeedExpense(TODAY, "seed", wheat, 2, 100), 99)
    with pytest.raises(DatabaseError):
        db.save_field(Field(1, 2, "loam"), 42)           # farmer 42 does not exist


def test_save_with_wrong_object_type(db, wheat):
    with pytest.raises(InvalidInputError):
        db.save_expense(wheat, 1)
    with pytest.raises(InvalidInputError):
        db.save_farmer("Ali")


def test_crops_table(db, wheat, rice):
    db.save_crop(wheat)
    db.save_crop(rice)
    wheat.water_need = 999
    db.save_crop(wheat)                                   # update, not a second row
    crops = {c.name: c for c in db.load_crops()}
    assert set(crops) == {"Wheat", "Rice"} and crops["Wheat"].water_need == 999


def test_farmer_lookup(db, farmer):
    assert db.farmer_exists(1) is False
    with pytest.raises(DatabaseError):
        db.load_farmer(1)
    db.save_farmer(farmer)
    assert db.farmer_exists(1) is True


def test_old_database_layout_is_detected(tmp_path):
    path = tmp_path / "old.db"
    old = sqlite3.connect(path)
    old.execute("CREATE TABLE expenses(field_id INTEGER, kind TEXT, amount REAL)")
    old.commit()
    old.close()
    with pytest.raises(DatabaseError):
        DatabaseManager(path)


def test_cannot_open_database_in_missing_folder(tmp_path):
    with pytest.raises(DatabaseError):
        DatabaseManager(tmp_path / "no_such_folder" / "x.db")


def test_context_manager_closes(tmp_path):
    with DatabaseManager(tmp_path / "ctx.db") as database:
        assert database.db_path.endswith("ctx.db")
    with pytest.raises(DatabaseError):               # the connection is closed now
        database.farmer_exists(1)
