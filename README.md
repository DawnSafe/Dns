# Proxy Pool

采集公开免费代理 IP，并并发验证可用性的命令行工具。

## 功能

- **多源采集**：聚合 ProxyScrape、GeoNode、proxy-list.download、GitHub 公开列表等多个来源
- **协议支持**：HTTP / HTTPS / SOCKS4 / SOCKS5
- **并发验证**：基于 `aiohttp` + `aiohttp-socks`，可配置超时与并发
- **去重合并**：按 `protocol://host:port` 去重，并合并多来源信息
- **结果导出**：JSON / TXT / CSV，同时维护 `*_latest.*` 最新副本
- **CLI**：一键流水线、单独验证文件、查看采集源

## 安装

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
pip install -e .
```

## 快速开始

```bash
# 查看内置采集源
proxy-pool sources

# 完整流水线：采集 → 验证 → 导出
proxy-pool run

# 仅使用部分源、限制验证数量（调试）
proxy-pool run --sources proxyscrape,geonode --limit 100 --concurrency 80

# 只采集不验证
proxy-pool run --skip-validate

# 验证本地文件中的代理列表
proxy-pool validate ./output/proxies_latest.txt
```

也可直接：

```bash
python -m proxy_pool run --limit 50
```

## 配置

复制 `config.example.yaml` 为 `config.yaml`：

```bash
cp config.example.yaml config.yaml
proxy-pool run -c config.yaml
```

主要字段：

| 区块 | 说明 |
|------|------|
| `collect.sources` | 启用的采集源；空列表表示全部 |
| `collect.timeout` | 单源采集超时 |
| `validate.test_urls` | 探测 URL（需能识别出口 IP） |
| `validate.concurrency` | 验证并发 |
| `validate.protocols` | 过滤协议 |
| `output.directory` | 输出目录 |
| `output.only_alive` | 是否只导出存活代理 |

## 输出示例

```
output/
  proxies_20240101_120000.json
  proxies_20240101_120000.txt
  proxies_20240101_120000.csv
  proxies_latest.json
  proxies_latest.txt
```

TXT 每行一条代理 URL：

```
http://203.0.113.10:8080
socks5://198.51.100.2:1080
```

## 架构

```
采集源 A/B/C ──► CollectorManager（并发采集 + 去重）
                        │
                        ▼
                 ProxyValidator（并发探测）
                        │
                        ▼
                 ResultExporter（json/txt/csv）
```

核心模块：

- `proxy_pool/collectors/` — 采集器与源管理
- `proxy_pool/validators/` — 可用性验证
- `proxy_pool/storage/` — 结果导出
- `proxy_pool/cli.py` — 命令行入口
- `proxy_pool/pipeline.py` — 流水线编排

## 测试

```bash
pip install -e ".[dev]"
pytest -q
```

## 使用注意

- 本工具仅采集**公开免费代理列表**中的地址，用于学习、网络测试与代理池研究。
- 免费代理稳定性差、可能被污染；请勿用于未授权访问、绕过安全控制或违法用途。
- 请遵守目标网站与采集源的服务条款与当地法律法规。
- 生产环境建议改用自有或商业代理，并配合鉴权、健康检查与轮换策略。

## License

MIT
