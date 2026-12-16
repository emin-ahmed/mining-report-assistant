from mra.keywords import keyword_vector, question_vector, tokens


def test_a_number_is_one_token_however_it_is_grouped():
    assert tokens("3,767 koz") == tokens("3 767 koz") == tokens("3767 koz") == ["3767", "koz"]
    assert tokens("US$1,600 per ounce") == ["us", "1600", "per", "ounce"]


def test_columns_of_a_table_are_not_joined_into_one_number():
    assert tokens("Proven   57   361   1.08") == ["proven", "57", "361", "1.08"]


def test_numbers_glued_to_units_are_separated():
    assert tokens("102,831kt at 1.42g/t") == ["102831", "kt", "at", "1.42", "g/t"]


def test_table_numbers_are_kept_whole():
    assert tokens("Table 15-1") == tokens("table 15.1".replace(".", "-")) == ["table", "15-1"]


def test_plural_and_singular_and_accents_meet():
    assert tokens("Mineral Reserves") == tokens("mineral reserve")
    assert tokens("Séguéla") == tokens("Seguela")
    assert tokens("gross loss") == ["gross", "loss"]


def test_repeated_words_weigh_more_but_less_and_less():
    once, twice, ten = (dict(zip(*keyword_vector("gold " * n, average_length=10))) for n in (1, 2, 10))
    (a,), (b,), (c,) = once.values(), twice.values(), ten.values()
    assert a < b < c < 2.3
    assert (b - a) > (c - b) / 8


def test_the_same_word_always_gets_the_same_index():
    assert keyword_vector("gold", 10)[0] == keyword_vector("Gold", 10)[0]


def test_empty_words_are_left_out_of_a_question():
    assert question_vector("What is the gold grade?") == question_vector("gold grade")
    assert question_vector("Quelle est la teneur en or ?") == question_vector("teneur or")


def test_a_question_of_only_empty_words_still_searches():
    assert question_vector("What is it?")[0]
