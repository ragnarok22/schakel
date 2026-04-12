from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.services.home_assistant.client import HomeAssistantClient


@pytest.fixture
def ha_client():
    return HomeAssistantClient(url="http://ha.local:8123", token="test-token")


@pytest.mark.asyncio
async def test_get_entity_states_sends_correct_request(ha_client):
    mock_response = MagicMock()
    mock_response.json.return_value = [{"entity_id": "light.salon", "state": "on"}]
    mock_response.raise_for_status = MagicMock()

    mock_client = AsyncMock()
    mock_client.get.return_value = mock_response
    mock_client.__aenter__ = AsyncMock(return_value=mock_client)
    mock_client.__aexit__ = AsyncMock(return_value=False)

    with patch(
        "app.services.home_assistant.client.httpx.AsyncClient", return_value=mock_client
    ):
        result = await ha_client.get_entity_states()

    mock_client.get.assert_called_once_with(
        "http://ha.local:8123/api/states",
        headers=ha_client._headers,
        timeout=10.0,
    )
    assert result == [{"entity_id": "light.salon", "state": "on"}]


@pytest.mark.asyncio
async def test_call_service_sends_correct_payload(ha_client):
    mock_response = MagicMock()
    mock_response.json.return_value = {}
    mock_response.raise_for_status = MagicMock()

    mock_client = AsyncMock()
    mock_client.post.return_value = mock_response
    mock_client.__aenter__ = AsyncMock(return_value=mock_client)
    mock_client.__aexit__ = AsyncMock(return_value=False)

    with patch(
        "app.services.home_assistant.client.httpx.AsyncClient", return_value=mock_client
    ):
        await ha_client.call_service(
            domain="timer",
            service="start",
            target={"entity_id": "timer.kitchen"},
            service_data={"duration": "00:10:00"},
        )

    mock_client.post.assert_called_once_with(
        "http://ha.local:8123/api/services/timer/start",
        headers=ha_client._headers,
        json={
            "target": {"entity_id": "timer.kitchen"},
            "service_data": {"duration": "00:10:00"},
        },
        timeout=10.0,
    )


@pytest.mark.asyncio
async def test_get_entities_summary_filters_domains(ha_client):
    states = [
        {
            "entity_id": "light.salon",
            "state": "on",
            "attributes": {"friendly_name": "Luz Salón"},
        },
        {
            "entity_id": "sensor.temperature",
            "state": "22.5",
            "attributes": {"friendly_name": "Temperatura"},
        },
        {
            "entity_id": "timer.kitchen",
            "state": "idle",
            "attributes": {"friendly_name": "Temporizador Cocina"},
        },
        {
            "entity_id": "automation.morning",
            "state": "on",
            "attributes": {"friendly_name": "Rutina Mañana"},
        },
    ]

    mock_response = MagicMock()
    mock_response.json.return_value = states
    mock_response.raise_for_status = MagicMock()

    mock_client = AsyncMock()
    mock_client.get.return_value = mock_response
    mock_client.__aenter__ = AsyncMock(return_value=mock_client)
    mock_client.__aexit__ = AsyncMock(return_value=False)

    with patch(
        "app.services.home_assistant.client.httpx.AsyncClient", return_value=mock_client
    ):
        summary = await ha_client.get_entities_summary()

    assert "light.salon (Luz Salón): on" in summary
    assert "timer.kitchen (Temporizador Cocina): idle" in summary
    assert "sensor.temperature" not in summary
    assert "automation.morning" not in summary


@pytest.mark.asyncio
async def test_call_service_omits_empty_target_and_data(ha_client):
    mock_response = MagicMock()
    mock_response.json.return_value = {}
    mock_response.raise_for_status = MagicMock()

    mock_client = AsyncMock()
    mock_client.post.return_value = mock_response
    mock_client.__aenter__ = AsyncMock(return_value=mock_client)
    mock_client.__aexit__ = AsyncMock(return_value=False)

    with patch(
        "app.services.home_assistant.client.httpx.AsyncClient", return_value=mock_client
    ):
        await ha_client.call_service(domain="scene", service="turn_on")

    mock_client.post.assert_called_once_with(
        "http://ha.local:8123/api/services/scene/turn_on",
        headers=ha_client._headers,
        json={},
        timeout=10.0,
    )
