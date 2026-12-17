"""Generate sample farmers, fields and harvest records for testing.

    python seed_data.py            # creates farmers 1, 2 and 3 in smart_farming.db
    python seed_data.py --force    # overwrite them if they already exist

All numbers are random sample data (the same every time, because the random
generator uses a fixed seed). They are not real farm records.
"""
import datetime as dt
import random
import sys

from crops import create_crop
from database import DEFAULT_DB_PATH, DatabaseManager
from expenses import LabourExpense, SeedExpense, WaterExpense
from exception import FarmError
from fertilizer import Fertilizer
from field import Field
from harvest import HarvestRecord
from models import Farmer

FARMERS = [
    ("Ali Khan", "0300-1234567", (33.59, 71.44)),         # around Kohat
    ("Bilal Ahmad", "0312-7654321", (34.01, 71.58)),      # around Peshawar
    ("Sana Gul", "0333-1112223", (30.20, 71.47)),         # around Multan
]
CROP_NAMES = ["Wheat", "Rice", "Cotton", "Sugarcane"]
SOILS = ["loam", "clay", "sandy loam"]
PRICE_PER_KG = {"Wheat": (80, 95), "Rice": (120, 170), "Cotton": (180, 230), "Sugarcane": (9, 12)}
FERTILIZERS = {"Urea": (90, 110), "DAP": (230, 260)}
TODAY = dt.date(2026, 12, 15)


def build_farmer(farmer_id, name, phone, location, rng):
    """One farmer with two fields; every field has 1-2 crops with costs and a harvest."""
    farmer = Farmer(name, phone, farmer_id)
    for number in (1, 2):
        field = Field(farmer_id * 10 + number, round(rng.uniform(2, 12), 1), rng.choice(SOILS))
        field.set_location(round(location[0] + rng.uniform(-0.05, 0.05), 4),
                           round(location[1] + rng.uniform(-0.05, 0.05), 4))
        for crop_name in rng.sample(CROP_NAMES, rng.randint(1, 2)):
            crop = create_crop(crop_name)
            field.add_crop(crop)
            sowing = TODAY - dt.timedelta(days=rng.randint(200, 300))
            field.add_expense(SeedExpense(sowing, f"{crop_name} seed", crop,
                                          round(field.area * rng.uniform(20, 50)),
                                          rng.randint(80, 200)))
            field.add_expense(LabourExpense(sowing, f"{crop_name} labour", crop,
                                            rng.randint(2, 6), rng.randint(3, 10),
                                            rng.randint(800, 1200)))
            field.add_expense(WaterExpense(sowing, f"{crop_name} irrigation", crop,
                                           round(field.area * rng.uniform(5e4, 2e5)),
                                           round(rng.uniform(0.01, 0.03), 3)))
            low, high = PRICE_PER_KG[crop_name]
            field.add_harvest(HarvestRecord(
                crop, round(field.area * crop.average_yield * rng.uniform(0.7, 1.1)),
                rng.randint(low, high), TODAY - dt.timedelta(days=rng.randint(5, 60))))
        fert_type = rng.choice(list(FERTILIZERS))
        low, high = FERTILIZERS[fert_type]
        Fertilizer(fert_type, round(field.area * field.crops[0].fertilizer_need),
                   rng.randint(low, high)).apply(field)
        farmer.add_field(field)
    return farmer


def generate(db_path=None, seed=2026):
    """Create the sample farmers, save them in the database and return them."""
    rng = random.Random(seed)
    database = DatabaseManager(db_path or DEFAULT_DB_PATH)
    try:
        farmers = [build_farmer(i, name, phone, location, rng)
                   for i, (name, phone, location) in enumerate(FARMERS, start=1)]
        for farmer in farmers:
            database.save_farmer(farmer)
    finally:
        database.close()
    return farmers


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    force = "--force" in argv
    probe = DatabaseManager(DEFAULT_DB_PATH)
    exists = probe.farmer_exists(1)
    probe.close()
    if exists and not force:
        print("The database already has farmer 1. Use --force to overwrite the sample farmers.")
        return
    try:
        farmers = generate()
    except FarmError as err:
        print("Error:", err.message)
        return
    for farmer in farmers:
        print(f"{farmer.get_info()}  profit: Rs {farmer.total_profit:,.0f}")
    print("Start the program with:  python main.py 1   (or 2, 3)")


if __name__ == "__main__":
    main()
