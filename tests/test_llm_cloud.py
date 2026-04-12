from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.services.llm.cloud import CloudLLM, CloudProvider, PROVIDER_DEFAULTS


# ── Helpers ──────────────────────────────────────────────────────────


def _mock_httpx_client(json_payload: dict):
    mock_response = MagicMock()
    mock_response.json.return_value = json_payload
    mock_response.raise_for_status = MagicMock()

    mock_client = AsyncMock()
    mock_client.post.return_value = mock_response
    mock_client.__aenter__ = AsyncMock(return_value=mock_client)
    mock_client.__aexit__ = AsyncMock(return_value=False)
    return mock_client


OPENAI_RESPONSE = {"choices": [{"message": {"content": "Respuesta de OpenAI."}}]}
ANTHROPIC_RESPONSE = {"content": [{"type": "text", "text": "Respuesta de Anthropic."}]}
MISTRAL_RESPONSE = {"choices": [{"message": {"content": "Respuesta de Mistral."}}]}


# ── Provider defaults ────────────────────────────────────────────────


def test_openai_defaults():
    llm = CloudLLM(provider="openai", api_key="sk-test")
    assert llm._model == "gpt-5.4-mini"
    assert "openai.com" in llm._base_url


def test_anthropic_defaults():
    llm = CloudLLM(provider="anthropic", api_key="sk-test")
    assert llm._model == "claude-sonnet-4-6"
    assert "anthropic.com" in llm._base_url


def test_mistral_defaults():
    llm = CloudLLM(provider="mistral", api_key="sk-test")
    assert llm._model == "mistral-small-latest"
    assert "mistral.ai" in llm._base_url


def test_custom_base_url_and_model_override_defaults():
    llm = CloudLLM(
        provider="openai",
        api_key="sk-test",
        base_url="https://custom.api/v1",
        model="custom-model",
    )
    assert llm._base_url == "https://custom.api/v1"
    assert llm._model == "custom-model"


def test_invalid_provider_raises():
    with pytest.raises(ValueError):
        CloudLLM(provider="not-a-provider", api_key="sk-test")


# ── OpenAI ───────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_openai_chat_sends_correct_request():
    mock_client = _mock_httpx_client(OPENAI_RESPONSE)

    with patch("app.services.llm.cloud.httpx.AsyncClient", return_value=mock_client):
        llm = CloudLLM(provider="openai", api_key="sk-test", model="gpt-5.4-mini")
        result = await llm.chat("Responde en español.", "¿Hola?")

    assert result == "Respuesta de OpenAI."
    call_kwargs = mock_client.post.call_args
    assert "/chat/completions" in call_kwargs.args[0]
    assert "Bearer sk-test" in call_kwargs.kwargs["headers"]["Authorization"]
    body = call_kwargs.kwargs["json"]
    assert body["model"] == "gpt-5.4-mini"
    assert len(body["messages"]) == 2


# ── Anthropic ────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_anthropic_chat_sends_correct_request():
    mock_client = _mock_httpx_client(ANTHROPIC_RESPONSE)

    with patch("app.services.llm.cloud.httpx.AsyncClient", return_value=mock_client):
        llm = CloudLLM(provider="anthropic", api_key="sk-ant-test")
        result = await llm.chat("Responde en español.", "¿Hola?")

    assert result == "Respuesta de Anthropic."
    call_kwargs = mock_client.post.call_args
    assert "/v1/messages" in call_kwargs.args[0]
    headers = call_kwargs.kwargs["headers"]
    assert headers["x-api-key"] == "sk-ant-test"
    assert headers["anthropic-version"] == "2023-06-01"
    body = call_kwargs.kwargs["json"]
    assert body["system"] == "Responde en español."
    assert body["messages"] == [{"role": "user", "content": "¿Hola?"}]


# ── Mistral ──────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_mistral_chat_sends_correct_request():
    mock_client = _mock_httpx_client(MISTRAL_RESPONSE)

    with patch("app.services.llm.cloud.httpx.AsyncClient", return_value=mock_client):
        llm = CloudLLM(provider="mistral", api_key="ms-test")
        result = await llm.chat("Responde en español.", "¿Hola?")

    assert result == "Respuesta de Mistral."
    call_kwargs = mock_client.post.call_args
    assert "/chat/completions" in call_kwargs.args[0]
    assert "Bearer ms-test" in call_kwargs.kwargs["headers"]["Authorization"]
    body = call_kwargs.kwargs["json"]
    assert body["model"] == "mistral-small-latest"


# ── Provider registry ────────────────────────────────────────────────


def test_all_providers_have_required_keys():
    for provider in CloudProvider:
        defaults = PROVIDER_DEFAULTS[provider]
        assert "base_url" in defaults
        assert "default_model" in defaults
        assert "models" in defaults
        assert defaults["default_model"] in defaults["models"]
