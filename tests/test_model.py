import pytest

from mra.model import ModelError, OutOfCredit, refusal


def test_missing_credit_is_told_with_what_to_do():
    error = refusal(402, "Error code: 402 - This request would exceed your available credits")
    assert isinstance(error, OutOfCredit) and "openrouter.ai/settings/credits" in str(error) and "402" not in str(error)


@pytest.mark.parametrize("status, words", [(401, "not valid"), (500, "down")])
def test_other_refusals_are_model_errors(status, words):
    error = refusal(status, "down")
    assert type(error) is ModelError and words in str(error)


def test_free_models_are_offered_and_their_hosts_may_keep_the_data():
    from mra.model import MODELS, hosts
    assert MODELS["glm"].endswith(":free")
    free, paid = hosts(MODELS["glm"]), hosts(MODELS["deepseek"])
    assert free["data_collection"] == "allow" and "quantizations" not in free and free["require_parameters"]
    assert paid["data_collection"] == "deny" and "fp8" in paid["quantizations"]
