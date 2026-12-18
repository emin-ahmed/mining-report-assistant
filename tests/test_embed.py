import pytest

from mra.embed import LONGEST, REVISION, check_lengths, stay_offline_if_possible


def test_a_card_that_would_be_cut_short_is_refused():
    with pytest.raises(ValueError, match="second card"):
        check_lengths(["first card", "second card"], [LONGEST, LONGEST + 1])


def test_cards_up_to_the_limit_are_accepted():
    check_lengths(["first card"], [LONGEST])


def test_the_model_on_this_computer_is_used_without_going_online(tmp_path):
    model = tmp_path / "hub" / "models--BAAI--bge-m3" / "snapshots" / REVISION / "pytorch_model.bin"
    model.parent.mkdir(parents=True)
    model.touch()
    settings = {"HF_HOME": str(tmp_path)}
    stay_offline_if_possible(settings)
    assert settings["HF_HUB_OFFLINE"] == "1"


def test_the_model_is_downloaded_only_when_it_is_missing(tmp_path, capsys):
    settings = {"HF_HOME": str(tmp_path)}
    stay_offline_if_possible(settings)
    assert "HF_HUB_OFFLINE" not in settings and "first time" in capsys.readouterr().err
