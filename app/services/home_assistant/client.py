import httpx

ACTIONABLE_DOMAINS = frozenset(
    {
        "climate",
        "cover",
        "fan",
        "input_boolean",
        "light",
        "lock",
        "media_player",
        "scene",
        "script",
        "switch",
        "timer",
    }
)


class HomeAssistantClient:
    def __init__(self, url: str, token: str) -> None:
        self._base_url = url.rstrip("/")
        self._headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        }

    async def get_entity_states(self) -> list[dict]:
        """Fetch all entity states from Home Assistant."""
        async with httpx.AsyncClient() as client:
            response = await client.get(
                f"{self._base_url}/api/states",
                headers=self._headers,
                timeout=10.0,
            )
            response.raise_for_status()
            return response.json()

    async def call_service(
        self,
        domain: str,
        service: str,
        target: dict | None = None,
        service_data: dict | None = None,
    ) -> dict:
        """Call a Home Assistant service."""
        payload: dict = {}
        if target:
            payload["target"] = target
        if service_data:
            payload["service_data"] = service_data

        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"{self._base_url}/api/services/{domain}/{service}",
                headers=self._headers,
                json=payload,
                timeout=10.0,
            )
            response.raise_for_status()
            return response.json()

    async def get_entities_summary(self) -> str:
        """Build a compact entity summary for LLM context.

        Returns one line per actionable entity, e.g.:
          light.salon (Luz Salón): on
          timer.kitchen (Temporizador Cocina): idle
        """
        states = await self.get_entity_states()
        lines = []
        for entity in states:
            entity_id = entity["entity_id"]
            domain = entity_id.split(".")[0]
            if domain not in ACTIONABLE_DOMAINS:
                continue
            friendly = entity.get("attributes", {}).get("friendly_name", entity_id)
            state = entity["state"]
            lines.append(f"{entity_id} ({friendly}): {state}")
        return "\n".join(lines)
