from database import DatabaseManager
from exception import DatabaseError, FarmError
from menu import Menu
from models import Farmer

DB_PATH = "smart_farming.db"
FARMER_ID = 1


def main():
    try:
        database = DatabaseManager(DB_PATH)
        if database.farmer_exists(FARMER_ID):
            farmer = database.load_farmer(FARMER_ID)
        else:
            farmer = None
            while farmer is None:
                try:
                    farmer = Farmer(input("Your name: "), input("Phone: "), FARMER_ID)
                except FarmError as err:
                    print("Error:", err.message)
    except DatabaseError as err:
        print("Error:", err.message)
        return
    Menu(database, farmer).run()


if __name__ == "__main__":
    main()
