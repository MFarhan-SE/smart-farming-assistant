import seed_data
from database import DatabaseManager


def test_sample_data_is_complete_and_saved(tmp_path):
    path = tmp_path / "sample.db"
    farmers = seed_data.generate(path, seed=1)
    assert [f.farmer_id for f in farmers] == [1, 2, 3]
    db = DatabaseManager(path)
    for farmer in farmers:
        loaded = db.load_farmer(farmer.farmer_id)
        assert len(loaded.fields) == 2
        for field in loaded.fields:
            assert field.crops and field.expenses and field.harvests and field.fertilizers
            assert field.latitude is not None and field.total_income > 0
        assert round(loaded.total_profit, 2) == round(farmer.total_profit, 2)


def test_same_seed_gives_the_same_data(tmp_path):
    first = seed_data.generate(tmp_path / "a.db", seed=7)
    second = seed_data.generate(tmp_path / "b.db", seed=7)
    assert [f.total_profit for f in first] == [f.total_profit for f in second]


def test_field_ids_are_unique_across_farmers(tmp_path):
    farmers = seed_data.generate(tmp_path / "c.db")
    ids = [f.field_id for farmer in farmers for f in farmer.fields]
    assert len(ids) == len(set(ids)) == 6


def test_main_does_not_overwrite_without_force(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(seed_data, "DEFAULT_DB_PATH", tmp_path / "d.db")
    seed_data.main([])
    first = capsys.readouterr().out
    assert "Start the program" in first
    seed_data.main([])
    assert "already has farmer 1" in capsys.readouterr().out
    seed_data.main(["--force"])
    assert "Start the program" in capsys.readouterr().out
