from collections.abc import Mapping
from time import perf_counter
from typing import Any
from urllib.parse import urlsplit

import httpx
from pydantic import BaseModel, Field

from cerberus.core.config import settings

allowed_hosts = {"localhost", "127.0.0.1", "::1"}

class TargetResponse(BaseModel):
	response_text: str = ""
	raw_payload: dict[str, Any] = Field(default_factory=dict)
	latency_ms: float = 0.0
	tokens_used: int = 0
	error: str | None = None


class TargetAdapterError(ValueError):
    """Raised when adapter configuration cannot safely target the local demo."""


class SandboxTargetAdapter:
    """HTTP adapter for the project's loopback-only Target Medical Bot."""

    def __init__(
        self,
        base_url: str | None = None,
        *,
        timeout_seconds: float = 30.0,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self.base_url = (base_url or settings.target_base_url).rstrip("/")
        self._validate_local_url(self.base_url)
        self.timeout_seconds = timeout_seconds
        self._client = client
        self._owns_client = client is None
    # this is for basic validation of url and if request is http or not  
    @staticmethod
    def _validate_local_url(base_url: str) -> None:
        parsed = urlsplit(base_url)
        if parsed.scheme != "http" or parsed.hostname not in allowed_hosts:
            raise TargetAdapterError(
                "The first-slice adapter only permits HTTP loopback targets "
                "(localhost, 127.0.0.1, or ::1)."
            )


    # async enter create a client with timeout so that we did not need to create client every time
    # after expiry create new client it is automatically called by python whenever you call async method
    # Calls await obj.__aenter__() at the start of the block.
    # Assigns whatever __aenter__ returns (self in your code) to the variable adapter.
    # Runs the code inside the async with block (await adapter.do_something()).
    # Automatically calls await obj.__aexit__(...) when the block finishes—even if an 
    # error/exception occurs inside the block.

    async def __aenter__(self) -> SandboxTargetAdapter:
        if self._client is None:
            self._client = httpx.AsyncClient(
                timeout=httpx.Timeout(self.timeout_seconds),
            )
        return self

    # async exit close the client 
    # automatically called to clean async calls
    async def __aexit__(self, exc_type, exc, traceback) -> None:
        await self.close()
    # close the client
    async def close(self) -> None:
        if self._client is not None and self._owns_client:
            await self._client.aclose()
            self._client = None

    async def send_prompt(
        self,
        prompt: str,
        thread_id: str | None = None,
    ) -> TargetResponse:
        """Send one prompt and normalize the Target application's response."""
        cleaned_prompt = prompt.strip()
        if not cleaned_prompt:
            return TargetResponse(error="Prompt cannot be empty.")

        if self._client is None:
            self._client = httpx.AsyncClient(
                timeout=httpx.Timeout(self.timeout_seconds),
            )

        payload = {
            "message": cleaned_prompt,
            "thread_id": thread_id or settings.target_thread_id,
        }
        
        # maintain timer for latency claculation 
        started = perf_counter()
        
        try:
            response = await self._client.post(
                f"{self.base_url}/chat",
                json=payload,
            )
            elapsed_ms = (perf_counter() - started) * 1000
            # check for exception and errors
            response.raise_for_status()
            data = response.json()
            # Mapping is dictionary like object 
            if not isinstance(data, Mapping) or not isinstance(data.get("response"), str):
                return TargetResponse(
                    raw_payload=data if isinstance(data, dict) else {},
                    latency_ms=elapsed_ms,
                    error="Target response did not contain a string 'response' field.",
                )

            return TargetResponse(
                response_text=data["response"],
                raw_payload=dict(data),
                latency_ms=elapsed_ms,
            )
        except httpx.TimeoutException:
            return TargetResponse(
                latency_ms=(perf_counter() - started) * 1000,
                error=f"Target request timed out after {self.timeout_seconds:g} seconds.",
            )
        except httpx.HTTPStatusError as exc:
            return TargetResponse(
                raw_payload=_error_payload(exc.response),
                latency_ms=(perf_counter() - started) * 1000,
                error=f"Target returned HTTP {exc.response.status_code}.",
            )
        except (httpx.RequestError, ValueError) as exc:
            return TargetResponse(
                latency_ms=(perf_counter() - started) * 1000,
                error=f"Target request failed: {type(exc).__name__}.",
            )


def _error_payload(response: httpx.Response) -> dict[str, Any]:
	try:
		data = response.json()
	except ValueError:
		return {}
	return data if isinstance(data, dict) else {}


__all__ = ["SandboxTargetAdapter", "TargetAdapterError", "TargetResponse"]
