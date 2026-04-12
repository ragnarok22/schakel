import asyncio
import logging
import sys

import spotipy
from spotipy.oauth2 import CacheFileHandler, SpotifyOAuth

logger = logging.getLogger(__name__)

SCOPES = (
    "user-modify-playback-state user-read-playback-state user-read-currently-playing"
)


class SpotifyClient:
    """Thin wrapper around spotipy for voice-controlled playback."""

    def __init__(
        self,
        client_id: str,
        client_secret: str,
        redirect_uri: str = "http://localhost:8888/callback",
        token_cache_path: str = ".spotify_cache",
    ) -> None:
        self._available = False

        if not client_id or not client_secret:
            logger.info("Spotify credentials not configured; music features disabled.")
            return

        cache_handler = CacheFileHandler(cache_path=token_cache_path)
        auth_manager = SpotifyOAuth(
            client_id=client_id,
            client_secret=client_secret,
            redirect_uri=redirect_uri,
            scope=SCOPES,
            cache_handler=cache_handler,
            open_browser=False,
        )

        token_info = cache_handler.get_cached_token()
        if token_info is None:
            logger.warning(
                "No cached Spotify token found. "
                "Run 'python -m app.services.music.spotify' to authenticate."
            )
            return

        self._sp = spotipy.Spotify(auth_manager=auth_manager)
        self._available = True
        logger.info("Spotify client initialized successfully.")

    @property
    def available(self) -> bool:
        return self._available

    def _get_active_device_id(self) -> str | None:
        """Return the active device ID, or the first available one."""
        devices = self._sp.devices()["devices"]
        if not devices:
            return None
        for d in devices:
            if d["is_active"]:
                return d["id"]
        return devices[0]["id"]

    async def play_track(self, query: str) -> str:
        """Search for a track and start playback."""
        results = await asyncio.to_thread(
            self._sp.search, q=query, type="track", limit=1, market="ES"
        )
        tracks = results["tracks"]["items"]
        if not tracks:
            return f"No encontré ninguna canción con '{query}'."

        track = tracks[0]
        device_id = await asyncio.to_thread(self._get_active_device_id)
        if device_id is None:
            return "No hay ningún dispositivo de Spotify activo."

        await asyncio.to_thread(
            self._sp.start_playback, device_id=device_id, uris=[track["uri"]]
        )
        artist = track["artists"][0]["name"]
        return f"Reproduciendo {track['name']} de {artist}."

    async def play_artist(self, query: str) -> str:
        """Search for an artist and start playback of their top tracks."""
        results = await asyncio.to_thread(
            self._sp.search, q=query, type="artist", limit=1, market="ES"
        )
        artists = results["artists"]["items"]
        if not artists:
            return f"No encontré ningún artista con '{query}'."

        artist = artists[0]
        device_id = await asyncio.to_thread(self._get_active_device_id)
        if device_id is None:
            return "No hay ningún dispositivo de Spotify activo."

        await asyncio.to_thread(
            self._sp.start_playback,
            device_id=device_id,
            context_uri=artist["uri"],
        )
        return f"Reproduciendo música de {artist['name']}."

    async def play_album(self, query: str) -> str:
        """Search for an album and start playback."""
        results = await asyncio.to_thread(
            self._sp.search, q=query, type="album", limit=1, market="ES"
        )
        albums = results["albums"]["items"]
        if not albums:
            return f"No encontré ningún álbum con '{query}'."

        album = albums[0]
        device_id = await asyncio.to_thread(self._get_active_device_id)
        if device_id is None:
            return "No hay ningún dispositivo de Spotify activo."

        await asyncio.to_thread(
            self._sp.start_playback,
            device_id=device_id,
            context_uri=album["uri"],
        )
        artist = album["artists"][0]["name"]
        return f"Reproduciendo {album['name']} de {artist}."

    async def play_playlist(self, query: str) -> str:
        """Search for a playlist and start playback."""
        results = await asyncio.to_thread(
            self._sp.search, q=query, type="playlist", limit=1, market="ES"
        )
        playlists = results["playlists"]["items"]
        if not playlists:
            return f"No encontré ninguna lista con '{query}'."

        playlist = playlists[0]
        device_id = await asyncio.to_thread(self._get_active_device_id)
        if device_id is None:
            return "No hay ningún dispositivo de Spotify activo."

        await asyncio.to_thread(
            self._sp.start_playback,
            device_id=device_id,
            context_uri=playlist["uri"],
        )
        return f"Reproduciendo la lista {playlist['name']}."

    async def pause(self) -> str:
        """Pause playback."""
        device_id = await asyncio.to_thread(self._get_active_device_id)
        if device_id is None:
            return "No hay ningún dispositivo de Spotify activo."
        await asyncio.to_thread(self._sp.pause_playback, device_id=device_id)
        return "Música pausada."

    async def resume(self) -> str:
        """Resume playback."""
        device_id = await asyncio.to_thread(self._get_active_device_id)
        if device_id is None:
            return "No hay ningún dispositivo de Spotify activo."
        await asyncio.to_thread(self._sp.start_playback, device_id=device_id)
        return "Reanudando la música."

    async def next_track(self) -> str:
        """Skip to the next track."""
        device_id = await asyncio.to_thread(self._get_active_device_id)
        if device_id is None:
            return "No hay ningún dispositivo de Spotify activo."
        await asyncio.to_thread(self._sp.next_track, device_id=device_id)
        return "Siguiente canción."

    async def previous_track(self) -> str:
        """Go back to the previous track."""
        device_id = await asyncio.to_thread(self._get_active_device_id)
        if device_id is None:
            return "No hay ningún dispositivo de Spotify activo."
        await asyncio.to_thread(self._sp.previous_track, device_id=device_id)
        return "Canción anterior."

    async def set_volume(self, level: int) -> str:
        """Set volume to a percentage (0-100)."""
        level = max(0, min(100, level))
        device_id = await asyncio.to_thread(self._get_active_device_id)
        if device_id is None:
            return "No hay ningún dispositivo de Spotify activo."
        await asyncio.to_thread(self._sp.volume, level, device_id=device_id)
        return f"Volumen al {level}%."


if __name__ == "__main__":
    from app.core.config import load_config

    config = load_config()
    if not config.spotify.client_id:
        print("Error: spotify.client_id not set in config.yaml")
        sys.exit(1)

    auth_manager = SpotifyOAuth(
        client_id=config.spotify.client_id,
        client_secret=config.spotify.client_secret,
        redirect_uri=config.spotify.redirect_uri,
        scope=SCOPES,
        cache_handler=CacheFileHandler(cache_path=config.spotify.token_cache_path),
    )
    sp = spotipy.Spotify(auth_manager=auth_manager)
    user = sp.current_user()
    print(f"Authenticated as: {user['display_name']} ({user['id']})")
    print(f"Token cached at: {config.spotify.token_cache_path}")
