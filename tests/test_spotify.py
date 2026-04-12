from unittest.mock import MagicMock, patch

import pytest

from app.services.music.spotify import SpotifyClient


class TestSpotifyClientInit:
    def test_unavailable_when_no_credentials(self):
        client = SpotifyClient(client_id="", client_secret="")
        assert client.available is False

    @patch("app.services.music.spotify.CacheFileHandler")
    @patch("app.services.music.spotify.SpotifyOAuth")
    def test_unavailable_when_no_cached_token(self, _mock_oauth, mock_cache_cls):
        mock_cache_cls.return_value.get_cached_token.return_value = None

        client = SpotifyClient(client_id="id", client_secret="secret")

        assert client.available is False

    @patch("app.services.music.spotify.spotipy.Spotify")
    @patch("app.services.music.spotify.CacheFileHandler")
    @patch("app.services.music.spotify.SpotifyOAuth")
    def test_available_when_token_cached(self, _mock_oauth, mock_cache_cls, _mock_sp):
        mock_cache_cls.return_value.get_cached_token.return_value = {
            "access_token": "tok"
        }

        client = SpotifyClient(client_id="id", client_secret="secret")

        assert client.available is True


def _make_client() -> SpotifyClient:
    """Create a SpotifyClient with a mocked spotipy.Spotify instance."""
    with (
        patch("app.services.music.spotify.CacheFileHandler") as mock_cache_cls,
        patch("app.services.music.spotify.SpotifyOAuth"),
        patch("app.services.music.spotify.spotipy.Spotify") as mock_sp_cls,
    ):
        mock_cache_cls.return_value.get_cached_token.return_value = {
            "access_token": "tok"
        }
        client = SpotifyClient(client_id="id", client_secret="secret")
        # Replace the internal _sp with a fresh MagicMock so tests can configure it
        client._sp = MagicMock()
        mock_sp_cls.return_value = client._sp
    return client


@pytest.fixture
def spotify():
    return _make_client()


class TestPlayTrack:
    @pytest.mark.asyncio
    async def test_plays_and_returns_confirmation(self, spotify):
        spotify._sp.search.return_value = {
            "tracks": {
                "items": [
                    {
                        "name": "Despacito",
                        "uri": "spotify:track:123",
                        "artists": [{"name": "Luis Fonsi"}],
                    }
                ]
            }
        }
        spotify._sp.devices.return_value = {
            "devices": [{"id": "dev1", "is_active": True}]
        }

        result = await spotify.play_track("Despacito")

        assert "Despacito" in result
        assert "Luis Fonsi" in result
        spotify._sp.start_playback.assert_called_once_with(
            device_id="dev1", uris=["spotify:track:123"]
        )

    @pytest.mark.asyncio
    async def test_no_results(self, spotify):
        spotify._sp.search.return_value = {"tracks": {"items": []}}

        result = await spotify.play_track("nonexistent")

        assert "No encontré" in result

    @pytest.mark.asyncio
    async def test_no_active_device(self, spotify):
        spotify._sp.search.return_value = {
            "tracks": {
                "items": [
                    {
                        "name": "Track",
                        "uri": "spotify:track:1",
                        "artists": [{"name": "Artist"}],
                    }
                ]
            }
        }
        spotify._sp.devices.return_value = {"devices": []}

        result = await spotify.play_track("Track")

        assert "No hay ningún dispositivo" in result


class TestPlayArtist:
    @pytest.mark.asyncio
    async def test_plays_artist(self, spotify):
        spotify._sp.search.return_value = {
            "artists": {"items": [{"name": "Bad Bunny", "uri": "spotify:artist:456"}]}
        }
        spotify._sp.devices.return_value = {
            "devices": [{"id": "dev1", "is_active": True}]
        }

        result = await spotify.play_artist("Bad Bunny")

        assert "Bad Bunny" in result
        spotify._sp.start_playback.assert_called_once_with(
            device_id="dev1", context_uri="spotify:artist:456"
        )

    @pytest.mark.asyncio
    async def test_no_results(self, spotify):
        spotify._sp.search.return_value = {"artists": {"items": []}}

        result = await spotify.play_artist("nonexistent")

        assert "No encontré" in result


class TestPlayAlbum:
    @pytest.mark.asyncio
    async def test_plays_album(self, spotify):
        spotify._sp.search.return_value = {
            "albums": {
                "items": [
                    {
                        "name": "Un Verano Sin Ti",
                        "uri": "spotify:album:789",
                        "artists": [{"name": "Bad Bunny"}],
                    }
                ]
            }
        }
        spotify._sp.devices.return_value = {
            "devices": [{"id": "dev1", "is_active": True}]
        }

        result = await spotify.play_album("Un Verano Sin Ti")

        assert "Un Verano Sin Ti" in result
        assert "Bad Bunny" in result


class TestPlayPlaylist:
    @pytest.mark.asyncio
    async def test_plays_playlist(self, spotify):
        spotify._sp.search.return_value = {
            "playlists": {
                "items": [{"name": "Top Hits", "uri": "spotify:playlist:abc"}]
            }
        }
        spotify._sp.devices.return_value = {
            "devices": [{"id": "dev1", "is_active": True}]
        }

        result = await spotify.play_playlist("Top Hits")

        assert "Top Hits" in result


class TestPlaybackControls:
    @pytest.mark.asyncio
    async def test_pause(self, spotify):
        spotify._sp.devices.return_value = {
            "devices": [{"id": "dev1", "is_active": True}]
        }

        result = await spotify.pause()

        assert "pausada" in result.lower()
        spotify._sp.pause_playback.assert_called_once_with(device_id="dev1")

    @pytest.mark.asyncio
    async def test_resume(self, spotify):
        spotify._sp.devices.return_value = {
            "devices": [{"id": "dev1", "is_active": True}]
        }

        result = await spotify.resume()

        assert "Reanudando" in result
        spotify._sp.start_playback.assert_called_once_with(device_id="dev1")

    @pytest.mark.asyncio
    async def test_next_track(self, spotify):
        spotify._sp.devices.return_value = {
            "devices": [{"id": "dev1", "is_active": True}]
        }

        result = await spotify.next_track()

        assert "Siguiente" in result
        spotify._sp.next_track.assert_called_once_with(device_id="dev1")

    @pytest.mark.asyncio
    async def test_previous_track(self, spotify):
        spotify._sp.devices.return_value = {
            "devices": [{"id": "dev1", "is_active": True}]
        }

        result = await spotify.previous_track()

        assert "anterior" in result.lower()
        spotify._sp.previous_track.assert_called_once_with(device_id="dev1")


class TestVolume:
    @pytest.mark.asyncio
    async def test_set_volume(self, spotify):
        spotify._sp.devices.return_value = {
            "devices": [{"id": "dev1", "is_active": True}]
        }

        result = await spotify.set_volume(70)

        assert "70%" in result
        spotify._sp.volume.assert_called_once_with(70, device_id="dev1")

    @pytest.mark.asyncio
    async def test_clamps_above_100(self, spotify):
        spotify._sp.devices.return_value = {
            "devices": [{"id": "dev1", "is_active": True}]
        }

        result = await spotify.set_volume(150)

        assert "100%" in result
        spotify._sp.volume.assert_called_once_with(100, device_id="dev1")

    @pytest.mark.asyncio
    async def test_clamps_below_0(self, spotify):
        spotify._sp.devices.return_value = {
            "devices": [{"id": "dev1", "is_active": True}]
        }

        result = await spotify.set_volume(-10)

        assert "0%" in result
        spotify._sp.volume.assert_called_once_with(0, device_id="dev1")


class TestDeviceFallback:
    @pytest.mark.asyncio
    async def test_falls_back_to_first_device(self, spotify):
        spotify._sp.devices.return_value = {
            "devices": [
                {"id": "inactive1", "is_active": False},
                {"id": "inactive2", "is_active": False},
            ]
        }
        spotify._sp.search.return_value = {
            "tracks": {
                "items": [
                    {
                        "name": "Track",
                        "uri": "spotify:track:1",
                        "artists": [{"name": "Artist"}],
                    }
                ]
            }
        }

        await spotify.play_track("Track")

        spotify._sp.start_playback.assert_called_once_with(
            device_id="inactive1", uris=["spotify:track:1"]
        )
