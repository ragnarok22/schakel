from enum import StrEnum

import httpx


class CloudProvider(StrEnum):
    OPENAI = "openai"
    ANTHROPIC = "anthropic"
    MISTRAL = "mistral"


PROVIDER_DEFAULTS: dict[CloudProvider, dict] = {
    CloudProvider.OPENAI: {
        "base_url": "https://api.openai.com/v1",
        "default_model": "gpt-5.4-mini",
        "models": [
            "gpt-5.4-mini",
            "gpt-5.4-nano",
            "gpt-5.1-mini",
            "o3-mini",
        ],
    },
    CloudProvider.ANTHROPIC: {
        "base_url": "https://api.anthropic.com",
        "default_model": "claude-sonnet-4-6",
        "models": [
            "claude-opus-4-6",
            "claude-sonnet-4-6",
            "claude-haiku-4-5-20251001",
        ],
    },
    CloudProvider.MISTRAL: {
        "base_url": "https://api.mistral.ai/v1",
        "default_model": "mistral-small-latest",
        "models": [
            "mistral-large-latest",
            "mistral-medium-latest",
            "mistral-small-latest",
        ],
    },
}


class CloudLLM:
    def __init__(
        self,
        provider: str = CloudProvider.OPENAI,
        api_key: str = "",
        base_url: str = "",
        model: str = "",
    ) -> None:
        self._provider = CloudProvider(provider)
        self._api_key = api_key
        defaults = PROVIDER_DEFAULTS[self._provider]
        self._base_url = (base_url or defaults["base_url"]).rstrip("/")
        self._model = model or defaults["default_model"]

    async def chat(self, system_prompt: str, user_message: str) -> str:
        """Send a chat request to the configured cloud provider."""
        if self._provider == CloudProvider.ANTHROPIC:
            return await self._chat_anthropic(system_prompt, user_message)
        return await self._chat_openai_compat(system_prompt, user_message)

    async def _chat_openai_compat(self, system_prompt: str, user_message: str) -> str:
        """OpenAI-compatible chat completions (OpenAI, Mistral)."""
        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"{self._base_url}/chat/completions",
                headers={
                    "Authorization": f"Bearer {self._api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": self._model,
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_message},
                    ],
                    "temperature": 0.3,
                    "max_tokens": 256,
                },
                timeout=15.0,
            )
            response.raise_for_status()
            data = response.json()
            return data["choices"][0]["message"]["content"]

    async def _chat_anthropic(self, system_prompt: str, user_message: str) -> str:
        """Anthropic Messages API."""
        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"{self._base_url}/v1/messages",
                headers={
                    "x-api-key": self._api_key,
                    "anthropic-version": "2023-06-01",
                    "Content-Type": "application/json",
                },
                json={
                    "model": self._model,
                    "system": system_prompt,
                    "messages": [
                        {"role": "user", "content": user_message},
                    ],
                    "temperature": 0.3,
                    "max_tokens": 256,
                },
                timeout=15.0,
            )
            response.raise_for_status()
            data = response.json()
            return data["content"][0]["text"]
