from __future__ import annotations

import pytest

from proxy_pool.models import Proxy, ProxyProtocol
from proxy_pool.validators.checker import ProxyValidator, _extract_ip


def test_extract_ip_from_httpbin():
    assert _extract_ip('{"origin": "1.2.3.4"}') == "1.2.3.4"
    assert _extract_ip('{"origin": "1.2.3.4, 5.6.7.8"}') == "1.2.3.4"
    assert _extract_ip("not-json") is None


@pytest.mark.asyncio
async def test_validator_marks_bad_proxy_dead():
    proxy = Proxy(host="127.0.0.1", port=1, protocol=ProxyProtocol.HTTP)
    validator = ProxyValidator(
        test_urls=["http://httpbin.org/ip"],
        timeout=2,
        concurrency=1,
    )
    results = await validator.validate([proxy])
    assert len(results) == 1
    assert results[0].alive is False
    assert results[0].error
