from unittest.mock import AsyncMock, patch

import pytest

from app.services.llm.local import LocalLLM


@pytest.mark.asyncio
@patch("app.services.llm.local.AsyncClient")
async def test_chat_returns_content(mock_client_class):
    mock_client = AsyncMock()
    mock_client.chat.return_value = {
        "message": {"content": "La capital de Cuba es La Habana."}
    }
    mock_client_class.return_value = mock_client

    llm = LocalLLM(ollama_url="http://localhost:11434")
    result = await llm.chat(
        system_prompt="Responde en español.",
        user_message="¿Cuál es la capital de Cuba?",
        model="llama3:8b",
    )

    assert result == "La capital de Cuba es La Habana."
    mock_client.chat.assert_called_once()


@pytest.mark.asyncio
@patch("app.services.llm.local.AsyncClient")
async def test_chat_json_passes_format_and_schema(mock_client_class):
    mock_client = AsyncMock()
    mock_client.chat.return_value = {"message": {"content": '{"intent": "DOMOTICA"}'}}
    mock_client_class.return_value = mock_client

    schema = {"type": "object", "properties": {"intent": {"type": "string"}}}

    llm = LocalLLM(ollama_url="http://localhost:11434")
    result = await llm.chat_json(
        system_prompt="Clasifica.",
        user_message="enciende la luz",
        model="llama3:8b",
        json_schema=schema,
    )

    assert result == '{"intent": "DOMOTICA"}'
    call_kwargs = mock_client.chat.call_args.kwargs
    assert call_kwargs["format"] == schema
