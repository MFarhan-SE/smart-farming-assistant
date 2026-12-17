"""Start the Smart Farming Assistant.

    python main.py          # farmer number 1
    python main.py 2        # another farmer (for example one made by seed_data.py)
"""
import sys

from database import DEFAULT_DB_PATH, DatabaseManager
from exception import DatabaseError, FarmError
from menu import Menu
from models import Farmer


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    try:
        farmer_id = int(argv[0]) if argv else 1
    except ValueError:
        print("Error: the farmer number must be a whole number, for example: python main.py 2")
        return
    try:
        database = DatabaseManager(DEFAULT_DB_PATH)
        if database.farmer_exists(farmer_id):
            farmer = database.load_farmer(farmer_id)
        else:
            farmer = None
            while farmer is None:
                try:
                    farmer = Farmer(input("Your name: "), input("Phone: "), farmer_id)
                except FarmError as err:
                    print("Error:", err.message)
    except DatabaseError as err:
        print("Error:", err.message)
        return
    Menu(database, farmer).run()


if __name__ == "__main__":
    main()
