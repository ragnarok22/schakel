import yaml
from pathlib import Path

from pydantic import BaseModel, ValidationError


class ServerConfig(BaseModel):
    host: str = "0.0.0.0"
    port: int = 8000


class HomeAssistantConfig(BaseModel):
    url: str
    token: str


class AudioConfig(BaseModel):
    wake_word: str = "alexa"
    stt_model: str = "tiny"
    stt_language: str = "es"
    tts_voice: str = "es_ES-davefx-medium.onnx"


class LLMConfig(BaseModel):
    ollama_url: str = "http://localhost:11434"
    router_model: str = "llama3:8b"
    general_model: str = "llama3:8b"
    domotica_model: str = "llama3:8b"
    musica_model: str = "llama3:8b"
    cloud_api_key: str = ""
    cloud_base_url: str = "https://api.openai.com/v1"
    cloud_model: str = "gpt-5.4-mini"
    use_cloud: bool = False


class SpotifyConfig(BaseModel):
    client_id: str = ""
    client_secret: str = ""
    redirect_uri: str = "http://localhost:8888/callback"
    token_cache_path: str = ".spotify_cache"


class AppConfig(BaseModel):
    server: ServerConfig
    home_assistant: HomeAssistantConfig
    audio: AudioConfig = AudioConfig()
    llm: LLMConfig = LLMConfig()
    spotify: SpotifyConfig = SpotifyConfig()


def load_config(config_path: str = "config.yaml") -> AppConfig:
    path = Path(config_path)

    if not path.exists():
        raise FileNotFoundError(f"Configuration file not found at: {config_path}")

    with open(path, "r", encoding="utf-8") as f:
        data = yaml.safe_load(f)

    try:
        return AppConfig(**data)
    except ValidationError as e:
        print("Error validating config.yaml. Please check your formatting:")
        print(e)
        raise SystemExit(1)
