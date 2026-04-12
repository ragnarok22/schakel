from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.services.llm.cloud import CloudLLM


@pytest.mark.asyncio
async def test_chat_sends_correct_request():
    mock_response = MagicMock()
    mock_response.json.return_value = {
        "choices": [{"message": {"content": "La capital de Cuba es La Habana."}}]
    }
    mock_response.raise_for_status = MagicMock()

    mock_client = AsyncMock()
    mock_client.post.return_value = mock_response
    mock_client.__aenter__ = AsyncMock(return_value=mock_client)
    mock_client.__aexit__ = AsyncMock(return_value=False)

    with patch("app.services.llm.cloud.httpx.AsyncClient", return_value=mock_client):
        llm = CloudLLM(
            api_key="sk-test",
            base_url="https://api.openai.com/v1",
            model="gpt-5.4-mini",
        )
        result = await llm.chat(
            system_prompt="Responde en español.",
            user_message="¿Cuál es la capital de Cuba?",
        )

    assert result == "La capital de Cuba es La Habana."
    call_kwargs = mock_client.post.call_args
    assert "Bearer sk-test" in call_kwargs.kwargs["headers"]["Authorization"]
    body = call_kwargs.kwargs["json"]
    assert body["model"] == "gpt-5.4-mini"
    assert len(body["messages"]) == 2


@pytest.mark.asyncio
async def test_chat_returns_content_from_choices():
    mock_response = MagicMock()
    mock_response.json.return_value = {
        "choices": [{"message": {"content": "Respuesta breve."}}]
    }
    mock_response.raise_for_status = MagicMock()

    mock_client = AsyncMock()
    mock_client.post.return_value = mock_response
    mock_client.__aenter__ = AsyncMock(return_value=mock_client)
    mock_client.__aexit__ = AsyncMock(return_value=False)

    with patch("app.services.llm.cloud.httpx.AsyncClient", return_value=mock_client):
        llm = CloudLLM(api_key="sk-test")
        result = await llm.chat("system", "user")

    assert result == "Respuesta breve."
