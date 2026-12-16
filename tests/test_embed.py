import pytest

from mra.embed import LONGEST, check_lengths


def test_a_card_that_would_be_cut_short_is_refused():
    with pytest.raises(ValueError, match="second card"):
        check_lengths(["first card", "second card"], [LONGEST, LONGEST + 1])


def test_cards_up_to_the_limit_are_accepted():
    check_lengths(["first card"], [LONGEST])
