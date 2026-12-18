import pytest

from mra.catalog import load_reports
from mra.understand import Filters, is_french, understand

REPORTS = load_reports()


def reports_for(question):
    return understand(question, REPORTS).reports


@pytest.mark.parametrize("question, expected", [
    ("What are the reserves at Tasiast?", ["tasiast-2024"]),
    ("what are the reserves at TASIAST", ["tasiast-2024"]),
    ("Quelle est la puissance de la centrale de Loulo ?", ["loulo-gounkoto-2022"]),  # an alias
    ("Quel est le climat a Seguela ?", ["seguela-2020"]),  # typed without accents
    ("Compare Fekola and Loulo-Gounkoto", ["fekola-2023", "loulo-gounkoto-2022"]),  # in the order asked
    ("Does Sabodala-Massawa have a BIOX plant?", ["sabodala-massawa-2025"]),  # not Sabodala and Massawa as well
    ("What is mined at Sabodala?", ["sabodala-massawa-2025"]),  # the mine that replaced it
    ("What are the reserves at Syama?", []),
    ("How is the tailings dam managed?", []),
])
def test_mines_are_recognised(question, expected):
    assert reports_for(question) == expected


@pytest.mark.parametrize("question, expected", [
    ("How did Tasiast reserves change between 2019 and 2024?", ["tasiast-2019", "tasiast-2024"]),
    ("What were the reserves in the 2019 Tasiast report?", ["tasiast-2019"]),
    ("How have Tasiast reserves changed since 2019?", ["tasiast-2019", "tasiast-2024"]),
    ("Comment les réserves de Tasiast ont-elles évolué ?", ["tasiast-2019", "tasiast-2024"]),
    ("Did both 2022 reports on Asanko state reserves?", ["asanko-2022-02", "asanko-2022-12"]),
    ("What throughput should Bibiani reach from 2026?", ["bibiani-2023"]),  # a year that is not a report
    ("Compare the reserves of Tasiast and Essakane", ["tasiast-2024", "essakane-2023"]),  # compares mines, not editions
    ("What was mined at Sabodala in 2017?", ["sabodala-2017"]),
])
def test_editions_are_chosen_from_the_years_in_the_question(question, expected):
    assert reports_for(question) == expected


def test_a_country_is_recognised_only_when_no_mine_is_named():
    assert understand("Which mines in Ghana are underground?", REPORTS).country == "Ghana"
    assert understand("Quelles mines de Côte d'Ivoire utilisent le réseau ?", REPORTS).country == "Côte d'Ivoire"
    assert understand("Which mines in Ivory Coast use the grid?", REPORTS).country == "Côte d'Ivoire"
    assert understand("What does the government of Ghana own at Wassa?", REPORTS).country is None


@pytest.mark.parametrize("question, section", [
    ("What are the proven and probable reserves at Tasiast?", 15),
    ("Quelles sont les ressources de Kubi ?", 14),
    ("What does it cost to mine a tonne?", 21),
    ("Comment le site est-il alimenté en électricité ?", 18),
    ("What royalty is paid to the State?", 4),
    ("Comment traite-t-on les eaux usées de l'usine ?", 20),
])
def test_the_topic_points_to_the_section_of_the_standard(question, section):
    assert section in understand(question, REPORTS).sections


def test_a_question_without_a_known_topic_points_nowhere():
    assert understand("Who wrote the Tasiast report?", REPORTS).sections == []


@pytest.mark.parametrize("question, french", [
    ("Quelles sont les réserves de Fekola ?", True), ("Combien de femmes travaillent à Ity ?", True),
    ("Comment Ity est-il alimenté ?", True), ("What are the reserves at Séguéla?", False),
    ("Compare Fekola and Loulo-Gounkoto", False), ("Which mines are in Côte d'Ivoire?", False),
])
def test_french_is_recognised(question, french):
    assert is_french(question) == french


def filtered(question, **only):
    return understand(question, REPORTS, Filters(**only))


def test_a_chosen_mine_is_used_when_the_question_names_none():
    assert filtered("What are the proven and probable reserves?", mine="Chirano").reports == ["chirano-2021"]
    assert filtered("How have the reserves changed?", mine="Tasiast").reports == ["tasiast-2019", "tasiast-2024"]


def test_a_chosen_year_picks_the_edition():
    assert filtered("What are the reserves at Tasiast?", year=2019).reports == ["tasiast-2019"]
    assert filtered("What are the reserves?", mine="Tasiast", year=2019).reports == ["tasiast-2019"]
    assert filtered("What was mined?", mine="Sabodala-Massawa", year=2017).reports == ["sabodala-2017"]  # the mine it replaced


def test_filters_are_strict_and_say_which_mines_they_leave_out():
    other = filtered("What are the reserves at Fekola?", mine="Tasiast")
    assert other.reports == [] and other.left_out == ["Fekola"]
    assert filtered("What are the reserves at Fekola?", country="Ghana").left_out == ["Fekola"]
    assert filtered("What are the reserves at Fekola?", year=2015).left_out == ["Fekola"]
    half = filtered("Compare the reserves of Tasiast and Fekola", country="Mali")
    assert half.reports == ["fekola-2023"] and half.left_out == ["Tasiast"]


def test_a_chosen_country_applies_when_no_mine_is_named():
    assert filtered("Which mines are underground?", country="Ghana").country == "Ghana"
    assert filtered("Which mines in Mali are underground?", country="Ghana").left_out == ["Mali"]


def test_filters_that_match_no_report_leave_everything_out():
    assert filtered("What are the reserves?", mine="Chirano", year=2015).left_out == ["Chirano"]
