from ollama import AsyncClient


class LocalLLM:
    def __init__(self, ollama_url: str = "http://localhost:11434") -> None:
        self._client = AsyncClient(host=ollama_url)

    async def chat(
        self,
        system_prompt: str,
        user_message: str,
        model: str = "llama3:8b",
    ) -> str:
        """Send a chat completion and return the assistant's text."""
        response = await self._client.chat(
            model=model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_message},
            ],
            options={"temperature": 0.3, "num_predict": 256},
        )
        return response["message"]["content"]

    async def chat_json(
        self,
        system_prompt: str,
        user_message: str,
        model: str = "llama3:8b",
        json_schema: dict | None = None,
    ) -> str:
        """Chat expecting a JSON response. Returns the raw JSON string."""
        response = await self._client.chat(
            model=model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_message},
            ],
            format=json_schema if json_schema else "json",
            options={"temperature": 0, "num_predict": 512},
        )
        return response["message"]["content"]
