"""Models and example prompts offered by the calculator."""

from ecologits.model_repository import Model, ParametersMoE, models
from ecologits.utils.range_value import RangeValue

PROMPTS = [
    {"id": "tweet", "label": "Write a Tweet", "output_tokens": 50},
    {"id": "email", "label": "Write an email", "output_tokens": 170},
    {"id": "summary", "label": "Write an article summary", "output_tokens": 250},
    {"id": "chat", "label": "Small conversation with a chatbot", "output_tokens": 400},
    {"id": "report", "label": "Write a report of 5 pages", "output_tokens": 5000},
    {"id": "code", "label": "Write the code for this app", "output_tokens": 15000},
]

# Curated list shown by default (same as the Streamlit app's MAIN_MODELS).
MAIN_MODELS = {
    "openai": [
        "gpt-4o", "gpt-4o-mini", "gpt-4.1", "gpt-4.1-mini", "gpt-5", "gpt-5-mini", "gpt-5-nano",
        "gpt-5.5", "gpt-6-luna", "gpt-6-sol",
    ],
    "anthropic": [
        "claude-haiku-4-5-20251001", "claude-sonnet-4-5-20250929", "claude-opus-4-5-20251101",
        "claude-sonnet-4-6", "claude-opus-4-8", "claude-haiku-5-5", "claude-sonnet-5-5", "claude-opus-5-5",
    ],
    "cohere": [
        "c4ai-aya-expanse-32b", "command-a-03-2025", "command-r-08-2024", "command-r-plus-08-2024",
        "command-r7b-12-2024",
    ],
    "google_genai": [
        "gemma-4-31b-it", "gemini-2.5-flash-lite", "gemini-2.5-flash", "gemini-2.5-pro", "gemini-3.5-flash",
        "gemini-3.1-pro-preview",
    ],
    "mistralai": [
        "ministral-3b-latest", "ministral-8b-latest", "ministral-14b-latest", "mistral-small-latest",
        "mistral-medium-latest", "mistral-large-latest", "codestral-latest", "magistral-medium-latest",
    ],
    "huggingface_hub": [
        "meta-llama/Meta-Llama-3.1-8B", "meta-llama/Meta-Llama-3.1-70B", "meta-llama/Meta-Llama-3.1-405B",
        "meta-llama/Meta-Llama-3-8B", "meta-llama/Meta-Llama-3-70B", "meta-llama/Llama-2-7b",
        "meta-llama/Llama-2-13b", "meta-llama/Llama-2-70b", "meta-llama/CodeLlama-7b-hf",
        "meta-llama/CodeLlama-13b-hf", "meta-llama/CodeLlama-34b-hf", "meta-llama/CodeLlama-70b-hf",
        "microsoft/phi-1", "microsoft/phi-1_5", "microsoft/Phi-3-mini-128k-instruct",
        "microsoft/Phi-3-small-128k-instruct", "microsoft/Phi-3-medium-128k-instruct",
        "mistralai/Mistral-7B-v0.3", "mistralai/Mixtral-8x7B-v0.1", "mistralai/Mixtral-8x22B-v0.1",
        "mistralai/Codestral-22B-v0.1", "mistralai/Mathstral-7B-v0.1",
        "databricks/dolly-v1-6b", "databricks/dolly-v2-12b", "databricks/dolly-v2-7b", "databricks/dolly-v2-3b",
        "databricks/dbrx-base",
        "google/gemma-2-2b", "google/gemma-2-9b", "google/gemma-2-27b", "google/codegemma-2b",
        "google/codegemma-7b",
    ],
}

# Display name of the company behind a model. For Hugging Face models it comes from the namespace.
DEVELOPER_NAMES = {
    "openai": "OpenAI",
    "anthropic": "Anthropic",
    "cohere": "Cohere",
    "google_genai": "Google",
    "google": "Google",
    "mistralai": "MistralAI",
    "meta-llama": "Meta",
    "microsoft": "Microsoft",
    "databricks": "Databricks",
}


def developer_of(model: Model) -> str:
    provider = model.provider.value
    key = model.name.split("/")[0] if provider == "huggingface_hub" and "/" in model.name else provider
    return DEVELOPER_NAMES.get(key, key)


def display_name(model: Model) -> str:
    name = model.name.split("/")[-1]
    return name.replace("-latest", "").replace("-", " ").strip()


def _params(value) -> dict:
    if isinstance(value, RangeValue):
        return {"min": value.min, "max": value.max}
    return {"min": value, "max": value}


def describe(model: Model) -> dict:
    parameters = model.architecture.parameters
    if isinstance(parameters, ParametersMoE):
        total, active = parameters.total, parameters.active
    else:
        total = active = parameters
    return {
        "provider": model.provider.value,
        "name": model.name,
        "display_name": display_name(model),
        "developer": developer_of(model),
        "architecture": model.architecture.type.value,
        "total_parameters_b": _params(total),
        "active_parameters_b": _params(active),
        "warnings": [w.code for w in model.warnings],
    }


def list_models(include_all: bool = False) -> list[dict]:
    result = []
    for model in models.list_models():
        if include_all or model.name in MAIN_MODELS.get(model.provider.value, []):
            result.append(describe(model))
    return sorted(result, key=lambda m: (m["developer"], m["name"]))


def find(provider: str, name: str) -> Model | None:
    return models.find_model(provider=provider, model_name=name)
