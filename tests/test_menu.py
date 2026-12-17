import pytest

from database import DatabaseManager
from exception import WeatherAPIError
from menu import Menu
from models import Farmer
from weather import Weather


def run_menu(monkeypatch, db, farmer, answers):
    """Run the menu with scripted keyboard input."""
    replies = iter(answers)
    monkeypatch.setattr("builtins.input", lambda prompt="": next(replies))
    Menu(db, farmer).run()


@pytest.fixture
def db(tmp_path):
    return DatabaseManager(tmp_path / "menu.db")


def test_full_session_and_saved_data(monkeypatch, capsys, db, tmp_path):
    farmer = Farmer("Ali Khan", "0300-1234567", 1)
    run_menu(monkeypatch, db, farmer, [
        "1", "5", "loam", "31.5", "74.3",                  # add field with location
        "2", "1", "wheat",                                 # add crop
        "3", "1", "1", "seed", "good seed", "10", "150",   # seed expense 1500
        "3", "1", "1", "labour", "weeding", "2", "3", "500",   # labour 3000
        "4", "1", "Urea", "50", "20",                      # fertilizer 1000
        "5", "1", "1", "1000", "40",                       # harvest 40000
        "6",                                               # report
        "11",                                              # save
        "0", "n"])                                         # exit without extra save
    out = capsys.readouterr().out
    assert "TOTAL PROFIT: Rs 34,500.00" in out and "Saved." in out and "Goodbye!" in out
    loaded = DatabaseManager(tmp_path / "menu.db").load_farmer(1)
    assert loaded.total_profit == 34500
    assert loaded.fields[0].latitude == 31.5


def test_exit_can_save(monkeypatch, tmp_path, db):
    farmer = Farmer("Ali", "0300-1", 1)
    run_menu(monkeypatch, db, farmer, ["1", "2", "clay", "", "0", "y"])
    assert len(DatabaseManager(tmp_path / "menu.db").load_farmer(1).fields) == 1


def test_mistakes_print_an_error_and_the_menu_continues(monkeypatch, capsys, db):
    farmer = Farmer("Ali", "0300-1", 1)
    run_menu(monkeypatch, db, farmer, [
        "3",                      # no field yet
        "1", "abc",               # area is not a number
        "1", "-4", "loam", "",    # negative area
        "99",                     # unknown choice
        "0", "n"])
    out = capsys.readouterr().out
    assert "Add a field first." in out
    assert "Please enter a valid number." in out
    assert "Area must be greater than zero." in out
    assert "Invalid choice." in out and "Goodbye!" in out


def test_irrigation_uses_the_csv_when_the_api_is_down(monkeypatch, capsys, db):
    def api_down(lat, lon):
        raise WeatherAPIError("no internet")

    monkeypatch.setattr(Weather, "fetch_forecast", staticmethod(api_down))
    farmer = Farmer("Ali", "0300-1", 1)
    run_menu(monkeypatch, db, farmer, [
        "1", "2", "loam", "",
        "2", "1", "wheat",
        "9", "1", "1", "",        # field 1, crop 1, default weather csv
        "0", "n"])
    out = capsys.readouterr().out
    assert "Weather API unavailable" in out
    assert "IRRIGATE" in out and "SKIP (rain expected)" in out


def test_recommend_and_expert(monkeypatch, capsys, db):
    monkeypatch.setattr(Weather, "fetch_forecast",
                        staticmethod(lambda lat, lon: Weather.load_from_csv(
                            __import__("menu").SAMPLE_WEATHER_CSV)))
    farmer = Farmer("Ali", "0300-1", 1)
    run_menu(monkeypatch, db, farmer, ["8", "Rabi", "10", "Rabi", "0", "n"])
    out = capsys.readouterr().out
    assert "Recommended crop: Wheat" in out and "advises growing Wheat" in out


def test_main_starts_a_new_farmer_and_loads_him_next_time(monkeypatch, capsys, tmp_path):
    import main
    monkeypatch.setattr(main, "DEFAULT_DB_PATH", tmp_path / "main.db")
    replies = iter(["Ali Khan", "bad phone", "0300-1234567",   # second try works
                    "1", "3", "loam", "", "11", "0", "n"])
    monkeypatch.setattr("builtins.input", lambda prompt="": next(replies))
    main.main([])
    assert "Phone must contain only digits" in capsys.readouterr().out
    replies = iter(["0", "n"])                    # second start: no questions, farmer is loaded
    main.main([])
    assert "Goodbye!" in capsys.readouterr().out


def test_main_rejects_a_bad_farmer_number(capsys):
    import main
    main.main(["abc"])
    assert "must be a whole number" in capsys.readouterr().out
