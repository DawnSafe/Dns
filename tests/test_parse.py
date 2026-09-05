from __future__ import annotations

from proxy_pool.models import Proxy, ProxyProtocol
from proxy_pool.utils.parse import dedupe_proxies, is_valid_ip, parse_proxies_from_text


def test_parse_ip_port():
    text = "1.2.3.4:8080\n8.8.8.8 53\nbad\n999.1.1.1:80\n"
    proxies = parse_proxies_from_text(text, default_protocol=ProxyProtocol.HTTP, source="t")
    assert any(p.host == "1.2.3.4" and p.port == 8080 for p in proxies)
    assert any(p.host == "8.8.8.8" and p.port == 53 for p in proxies)
    assert not any(p.host.startswith("999") for p in proxies)


def test_parse_url_with_auth():
    text = "socks5://user:pass@10.0.0.1:1080"
    proxies = parse_proxies_from_text(text)
    assert len(proxies) == 1
    p = proxies[0]
    assert p.protocol == ProxyProtocol.SOCKS5
    assert p.username == "user"
    assert p.password == "pass"
    assert "user:pass@" in p.url


def test_dedupe_merges_sources():
    a = Proxy(host="1.1.1.1", port=80, protocol=ProxyProtocol.HTTP, source="a")
    b = Proxy(host="1.1.1.1", port=80, protocol=ProxyProtocol.HTTP, source="b", country="US")
    out = dedupe_proxies([a, b])
    assert len(out) == 1
    assert set(out[0].source.split(",")) == {"a", "b"}
    assert out[0].country == "US"


def test_is_valid_ip():
    assert is_valid_ip("192.168.0.1")
    assert not is_valid_ip("192.168.0.256")
    assert not is_valid_ip("abc")


def test_proxy_key_and_dict():
    p = Proxy(host="127.0.0.1", port=8080, protocol="http", source="x")
    assert p.key == "http://127.0.0.1:8080"
    data = p.to_dict()
    assert data["protocol"] == "http"
    assert data["port"] == 8080
