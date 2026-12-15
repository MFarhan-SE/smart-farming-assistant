from models import DatabaseManager,Farmer
from menu import Menu
from exception import DatabaseError

if __name__ == "__main__":
    database = DatabaseManager("smart_farming.db")
    try:
        user = database.load_farmer(1)
    except DatabaseError:
        user = Farmer(input("Your name: "), input("Phone: "), 1)
    Menu(database, user).run()