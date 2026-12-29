# smart-farming-assistant

A farm management system built with Python Object-Oriented Programming. A farmer records fields and crops, plans irrigation, tracks expenses, and sees the profit of each crop.

Semester project for the OOP course, Institute of Computing, KUST.

## Team

- Muhammad Farhan (SE120252027)
- Muhammad Obaid (SE120252035)

## Tech

Python 3, SQLite, Streamlit (web interface), Open-Meteo API, Git/GitHub

## Run

```
pip install -r requirements.txt
python seed_data.py     # optional: make 3 sample farmers (proposal: sample data for testing)
python -m streamlit run app.py    # web interface (opens in the browser)
python main.py          # console menu (farmer 1); "python main.py 2" opens farmer 2
python -m pytest        # run all tests
```

The first run asks for the farmer's name and phone. Data is saved to `smart_farming.db`
when you choose "Save to database" (or answer `y` when leaving). If the weather API is
not reachable, the program falls back to `data/sample_weather.csv`.

## Files (one module per UML class group)

| File | Classes |
|---|---|
| `models.py` | Person (abstract), Farmer, AgriExpert |
| `field.py` | Field |
| `crops.py` | Crop (abstract), Wheat, Rice, Cotton, Sugarcane |
| `expenses.py` | Expense (abstract), SeedExpense, LabourExpense, WaterExpense |
| `fertilizer.py`, `harvest.py` | Fertilizer, HarvestRecord |
| `weather.py`, `irrigation.py` | Weather (Open-Meteo), IrrigationSchedule |
| `recommender.py`, `report.py` | CropRecommender, Report |
| `database.py` | DatabaseManager (SQLite) |
| `menu.py`, `main.py` | Menu (console), program entry point |
| `app.py` | Streamlit web interface (uses the same classes, no logic repeated) |
| `seed_data.py` | sample farmers, fields, expenses and harvests for testing |
| `exception.py` | FarmError, InvalidInputError, WeatherAPIError, DatabaseError |
| `data/crops.csv` | Crop requirements (water, fertilizer, yield, season ...) |

The class diagram is `Smart_Farming_UML_Full.drawio`.
