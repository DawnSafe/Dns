from __future__ import annotations

import aiohttp

DEFAULT_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/json,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
}


def build_session(
    *,
    timeout: float = 20,
    headers: dict[str, str] | None = None,
) -> aiohttp.ClientSession:
    client_timeout = aiohttp.ClientTimeout(total=timeout)
    return aiohttp.ClientSession(
        timeout=client_timeout,
        headers={**DEFAULT_HEADERS, **(headers or {})},
        raise_for_status=False,
    )


async def fetch_text(
    session: aiohttp.ClientSession,
    url: str,
    *,
    method: str = "GET",
    **kwargs,
) -> str:
    async with session.request(method, url, **kwargs) as response:
        response.raise_for_status()
        return await response.text()


async def fetch_json(
    session: aiohttp.ClientSession,
    url: str,
    **kwargs,
):
    async with session.get(url, **kwargs) as response:
        response.raise_for_status()
        return await response.json(content_type=None)
