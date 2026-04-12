import json
from unittest.mock import AsyncMock

import pytest

from app.schemas.models import Intent
from app.services.llm.router import IntentRouter


@pytest.fixture
def mock_local_llm():
    return AsyncMock()


@pytest.fixture
def mock_cloud_llm():
    return AsyncMock()


@pytest.fixture
def mock_ha_client():
    client = AsyncMock()
    client.get_entities_summary.return_value = "light.salon (Luz Salón): on"
    return client


@pytest.fixture
def mock_spotify_client():
    client = AsyncMock()
    client.available = True
    client.play_track.return_value = "Reproduciendo Despacito de Luis Fonsi."
    client.play_artist.return_value = "Reproduciendo música de Bad Bunny."
    client.play_album.return_value = "Reproduciendo Un Verano Sin Ti de Bad Bunny."
    client.play_playlist.return_value = "Reproduciendo la lista Top Hits."
    client.pause.return_value = "Música pausada."
    client.resume.return_value = "Reanudando la música."
    client.next_track.return_value = "Siguiente canción."
    client.previous_track.return_value = "Canción anterior."
    client.set_volume.return_value = "Volumen al 70%."
    return client


@pytest.fixture
def router(mock_local_llm, mock_cloud_llm, mock_ha_client, mock_spotify_client):
    return IntentRouter(
        local_llm=mock_local_llm,
        cloud_llm=mock_cloud_llm,
        ha_client=mock_ha_client,
        spotify_client=mock_spotify_client,
        router_model="test-model",
        domotica_model="test-model",
        general_model="test-model",
        musica_model="test-model",
        use_cloud=False,
    )


@pytest.mark.asyncio
async def test_classifies_domotica_intent(router, mock_local_llm):
    mock_local_llm.chat_json.return_value = '{"intent": "DOMOTICA"}'

    intent = await router._classify("enciende la luz")

    assert intent == Intent.DOMOTICA


@pytest.mark.asyncio
async def test_classifies_general_intent(router, mock_local_llm):
    mock_local_llm.chat_json.return_value = '{"intent": "GENERAL"}'

    intent = await router._classify("¿cuál es la capital de Cuba?")

    assert intent == Intent.GENERAL


@pytest.mark.asyncio
async def test_classification_failure_defaults_to_general(router, mock_local_llm):
    mock_local_llm.chat_json.return_value = "not valid json"

    intent = await router._classify("algo raro")

    assert intent == Intent.GENERAL


@pytest.mark.asyncio
async def test_domotica_executes_ha_action(router, mock_local_llm, mock_ha_client):
    mock_local_llm.chat_json.side_effect = [
        '{"intent": "DOMOTICA"}',
        json.dumps(
            {
                "domain": "light",
                "service": "turn_off",
                "target": {"entity_id": "light.salon"},
                "service_data": {},
                "confirmation": "Luz del salón apagada.",
            }
        ),
    ]
    mock_ha_client.call_service.return_value = {}

    result = await router.route("apaga la luz del salón")

    assert result.intent == Intent.DOMOTICA
    assert result.text == "Luz del salón apagada."
    assert len(result.actions) == 1
    assert result.actions[0].domain == "light"
    mock_ha_client.call_service.assert_called_once_with(
        domain="light",
        service="turn_off",
        target={"entity_id": "light.salon"},
        service_data=None,
    )


@pytest.mark.asyncio
async def test_domotica_unknown_entity_returns_error_text(router, mock_local_llm):
    mock_local_llm.chat_json.side_effect = [
        '{"intent": "DOMOTICA"}',
        json.dumps(
            {
                "domain": "unknown",
                "service": "unknown",
                "target": {},
                "service_data": {},
                "confirmation": "No he encontrado ese dispositivo.",
            }
        ),
    ]

    result = await router.route("enciende el reactor nuclear")

    assert result.intent == Intent.DOMOTICA
    assert "no he encontrado" in result.text.lower()


@pytest.mark.asyncio
async def test_domotica_ha_failure_returns_error_text(
    router, mock_local_llm, mock_ha_client
):
    mock_local_llm.chat_json.side_effect = [
        '{"intent": "DOMOTICA"}',
        json.dumps(
            {
                "domain": "light",
                "service": "turn_on",
                "target": {"entity_id": "light.salon"},
                "service_data": {},
                "confirmation": "Hecho.",
            }
        ),
    ]
    mock_ha_client.call_service.side_effect = RuntimeError("connection refused")

    result = await router.route("enciende la luz")

    assert result.intent == Intent.DOMOTICA
    assert "error" in result.text.lower()


@pytest.mark.asyncio
async def test_general_uses_local_llm(router, mock_local_llm):
    mock_local_llm.chat_json.return_value = '{"intent": "GENERAL"}'
    mock_local_llm.chat.return_value = "La capital de Cuba es La Habana."

    result = await router.route("¿cuál es la capital de Cuba?")

    assert result.intent == Intent.GENERAL
    assert result.text == "La capital de Cuba es La Habana."
    mock_local_llm.chat.assert_called_once()


@pytest.mark.asyncio
async def test_general_uses_cloud_when_configured(
    mock_local_llm, mock_cloud_llm, mock_ha_client
):
    cloud_router = IntentRouter(
        local_llm=mock_local_llm,
        cloud_llm=mock_cloud_llm,
        ha_client=mock_ha_client,
        use_cloud=True,
    )
    mock_local_llm.chat_json.return_value = '{"intent": "GENERAL"}'
    mock_cloud_llm.chat.return_value = "Respuesta de la nube."

    result = await cloud_router.route("cuéntame un chiste")

    assert result.text == "Respuesta de la nube."
    mock_cloud_llm.chat.assert_called_once()
    mock_local_llm.chat.assert_not_called()


@pytest.mark.asyncio
async def test_musica_not_available_when_no_spotify(
    mock_local_llm, mock_cloud_llm, mock_ha_client
):
    router_no_spotify = IntentRouter(
        local_llm=mock_local_llm,
        cloud_llm=mock_cloud_llm,
        ha_client=mock_ha_client,
        spotify_client=None,
        use_cloud=False,
    )
    mock_local_llm.chat_json.return_value = '{"intent": "MUSICA"}'

    result = await router_no_spotify.route("pon música")

    assert result.intent == Intent.MUSICA
    assert "no está disponible" in result.text.lower()


@pytest.mark.asyncio
async def test_musica_not_available_when_spotify_unavailable(
    mock_local_llm, mock_cloud_llm, mock_ha_client, mock_spotify_client
):
    mock_spotify_client.available = False
    router_unavail = IntentRouter(
        local_llm=mock_local_llm,
        cloud_llm=mock_cloud_llm,
        ha_client=mock_ha_client,
        spotify_client=mock_spotify_client,
        use_cloud=False,
    )
    mock_local_llm.chat_json.return_value = '{"intent": "MUSICA"}'

    result = await router_unavail.route("pon música")

    assert result.intent == Intent.MUSICA
    assert "no está disponible" in result.text.lower()


@pytest.mark.asyncio
async def test_musica_play_track(router, mock_local_llm, mock_spotify_client):
    mock_local_llm.chat_json.side_effect = [
        '{"intent": "MUSICA"}',
        json.dumps(
            {
                "action": "play_track",
                "query": "Despacito",
                "value": None,
                "confirmation": "Reproduciendo Despacito.",
            }
        ),
    ]

    result = await router.route("pon Despacito")

    assert result.intent == Intent.MUSICA
    assert result.text == "Reproduciendo Despacito de Luis Fonsi."
    assert result.music_action.action == "play_track"
    mock_spotify_client.play_track.assert_called_once_with("Despacito")


@pytest.mark.asyncio
async def test_musica_pause(router, mock_local_llm, mock_spotify_client):
    mock_local_llm.chat_json.side_effect = [
        '{"intent": "MUSICA"}',
        json.dumps(
            {
                "action": "pause",
                "query": None,
                "value": None,
                "confirmation": "Música pausada.",
            }
        ),
    ]

    result = await router.route("para la música")

    assert result.intent == Intent.MUSICA
    assert result.text == "Música pausada."
    mock_spotify_client.pause.assert_called_once()


@pytest.mark.asyncio
async def test_musica_volume(router, mock_local_llm, mock_spotify_client):
    mock_local_llm.chat_json.side_effect = [
        '{"intent": "MUSICA"}',
        json.dumps(
            {
                "action": "volume",
                "query": None,
                "value": 70,
                "confirmation": "Volumen al 70%.",
            }
        ),
    ]

    result = await router.route("sube el volumen al 70")

    assert result.intent == Intent.MUSICA
    assert "70%" in result.text
    mock_spotify_client.set_volume.assert_called_once_with(70)


@pytest.mark.asyncio
async def test_musica_parsing_failure(router, mock_local_llm):
    mock_local_llm.chat_json.side_effect = [
        '{"intent": "MUSICA"}',
        "not valid json",
    ]

    result = await router.route("pon algo de música")

    assert result.intent == Intent.MUSICA
    assert "no he entendido" in result.text.lower()


@pytest.mark.asyncio
async def test_musica_spotify_failure(router, mock_local_llm, mock_spotify_client):
    mock_local_llm.chat_json.side_effect = [
        '{"intent": "MUSICA"}',
        json.dumps(
            {
                "action": "play_track",
                "query": "Despacito",
                "value": None,
                "confirmation": "Reproduciendo Despacito.",
            }
        ),
    ]
    mock_spotify_client.play_track.side_effect = RuntimeError("connection refused")

    result = await router.route("pon Despacito")

    assert result.intent == Intent.MUSICA
    assert "error" in result.text.lower()


@pytest.mark.asyncio
async def test_domotica_timer_action(router, mock_local_llm, mock_ha_client):
    mock_local_llm.chat_json.side_effect = [
        '{"intent": "DOMOTICA"}',
        json.dumps(
            {
                "domain": "timer",
                "service": "start",
                "target": {"entity_id": "timer.kitchen"},
                "service_data": {"duration": "00:10:00"},
                "confirmation": "Temporizador puesto a 10 minutos.",
            }
        ),
    ]
    mock_ha_client.call_service.return_value = {}

    result = await router.route("pon un temporizador de 10 minutos")

    assert result.text == "Temporizador puesto a 10 minutos."
    mock_ha_client.call_service.assert_called_once_with(
        domain="timer",
        service="start",
        target={"entity_id": "timer.kitchen"},
        service_data={"duration": "00:10:00"},
    )
