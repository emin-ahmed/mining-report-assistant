"""Talk to an open-weight language model through OpenRouter."""

import json
import os
from dataclasses import dataclass

from .catalog import ROOT

URL = "https://openrouter.ai/api/v1"
# Open-weight models. DeepSeek is MIT, Qwen Apache 2.0, GLM under its own permissive licence. The comparison is in docs/design.md.
# A name ending in ":free" costs nothing, within OpenRouter's daily limit, but its hosts may keep and train on what is sent.
MODELS = {"deepseek": "deepseek/deepseek-v4.1-flash-1017", "qwen": "qwen/qwen4-35b-a3b", "glm": "z-ai/glm-5.3:free"}
DEFAULT = "deepseek"
LONGEST_REPLY = 6_000  # tokens, the model's own thinking included. OpenRouter sets aside the price of all of them
TEXT = {"type": "string"}
SCHEMA = {"type": "object", "additionalProperties": False, "required": ["claims", "answered"], "properties": {
    "claims": {"type": "array", "items": {
        "type": "object", "additionalProperties": False, "required": ["card", "quotes", "text"],
        "properties": {"card": TEXT, "quotes": {"type": "array", "items": TEXT}, "text": TEXT}}},
    "answered": {"type": "boolean"}}}


class ModelError(Exception):
    """The model could not be reached, or its reply cannot be used."""


class OutOfCredit(ModelError):
    """No further question can be asked until credit is added."""


@dataclass(frozen=True)
class Reply:
    content: dict
    cost: float = 0.0  # US dollars
    provider: str | None = None


def api_key() -> str:
    if key := os.environ.get("OPENROUTER_API_KEY"):
        return key
    path = ROOT / ".env"
    for line in path.read_text(encoding="utf-8").splitlines() if path.exists() else []:
        name, _, value = line.partition("=")
        if name.strip() == "OPENROUTER_API_KEY" and value.strip():
            return value.strip().strip("'\"")
    raise ModelError("No OpenRouter key. Put OPENROUTER_API_KEY=your-key in the .env file.")


def hosts(name: str) -> dict:
    """Which hosts of a model OpenRouter may use. Paid: only hosts that keep nothing and run the model without heavy
    compression. Free: the only hosts there are, which may keep the data. What we send is public reports and the question."""
    if name.endswith(":free"):
        return {"require_parameters": True, "data_collection": "allow"}
    return {"require_parameters": True,  # only hosts that can enforce the form of the reply
            "data_collection": "deny",  # only hosts that do not keep or train on what we send
            "quantizations": ["fp8", "fp16", "bf16", "unknown"]}  # no heavily compressed copies


def refusal(status: int, message: str) -> ModelError:
    """What went wrong at OpenRouter, in words that say what to do."""
    if status == 402:
        return OutOfCredit("The OpenRouter account does not have enough credit to write an answer. Add some at openrouter.ai/settings/credits, then ask again.")
    return ModelError("OpenRouter: " + ("the key in the .env file is not valid." if status == 401 else message))


def read_reply(response: dict) -> Reply:
    """The content of a reply, or an error. OpenRouter can report a failure inside a reply that looks successful."""
    choice = (response.get("choices") or [{}])[0]
    if error := response.get("error") or choice.get("error"):
        raise ModelError(f"OpenRouter: {error.get('message', error)}")
    if choice.get("finish_reason") == "length":
        raise ModelError("The reply was cut off because it was too long.")
    try:
        content = json.loads(choice["message"]["content"])
        {c["text"] + c["card"] + "".join(c["quotes"]) for c in content["claims"]}
        bool(content["answered"])
    except (KeyError, TypeError, ValueError) as error:
        raise ModelError("The reply does not have the expected form.") from error
    return Reply(content, (response.get("usage") or {}).get("cost") or 0.0, response.get("provider"))


class OpenRouter:
    def __init__(self, name: str = DEFAULT):
        from openai import OpenAI
        self.name = MODELS.get(name, name)
        self._client = OpenAI(base_url=URL, api_key=api_key(), timeout=180, max_retries=3)

    def ask(self, messages: list[dict]) -> Reply:
        from openai import APIConnectionError, APIStatusError
        for last in (False, True):
            try:
                response = self._client.chat.completions.create(
                    model=self.name, messages=messages, temperature=0, seed=1, max_tokens=LONGEST_REPLY,
                    response_format={"type": "json_schema", "json_schema": {"name": "answer", "strict": True, "schema": SCHEMA}},
                    extra_body={"reasoning": {"effort": "low"}, "provider": hosts(self.name)})
                return read_reply(response.model_dump())
            except APIStatusError as error:
                raise refusal(error.status_code, error.message) from error
            except APIConnectionError as error:
                raise ModelError("OpenRouter cannot be reached. Check the internet connection.") from error
            except ModelError:
                if last:
                    raise
