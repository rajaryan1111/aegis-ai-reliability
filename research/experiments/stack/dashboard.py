"""Minimal Grafana OSS provisioning for the isolated shop profile."""

import json
from pathlib import Path

from research.experiments.stack.monitor import MAP


def provision(root: Path, prometheus_port: int):
    if type(prometheus_port) is not int or not 0 < prometheus_port <= 65535:
        raise ValueError("invalid port")
    for name in (
        "provisioning/datasources",
        "provisioning/dashboards",
        "provisioning/plugins",
        "provisioning/alerting",
        "views",
    ):
        (root / name).mkdir(parents=True, exist_ok=True)
    (root / "provisioning/datasources/shop.yaml").write_text(f"""apiVersion: 1
datasources:
  - name: Owned samples
    uid: shop
    type: prometheus
    url: http://127.0.0.1:{prometheus_port}
    access: proxy
    editable: false
    isDefault: true
    jsonData:
      httpMethod: POST
      timeInterval: 1s
      prometheusType: Prometheus
""")
    (root / "provisioning/dashboards/shop.yaml").write_text(f"""apiVersion: 1
providers:
  - name: Owned recordings
    type: file
    allowUiUpdates: false
    options:
      path: {json.dumps(str((root / "views").resolve()))}
""")
    datasource = {"type": "prometheus", "uid": "shop"}
    panels = []
    for i, (metric, title, unit) in enumerate(
        (
            ("latency_seconds", "Recorded median by revision", "s"),
            ("errors", "Errors per recording", "short"),
        )
    ):
        panels.append(
            {
                "id": i + 1,
                "title": title,
                "type": "timeseries",
                "datasource": datasource,
                "gridPos": {"x": 0, "y": i * 9, "w": 24, "h": 9},
                "fieldConfig": {
                    "defaults": {
                        "unit": unit,
                        "custom": {
                            "showPoints": "always",
                            "lineInterpolation": "stepAfter",
                        },
                    },
                    "overrides": [],
                },
                "targets": [
                    {
                        "refId": "A",
                        "datasource": datasource,
                        "expr": "aegis_" + metric + '{service="$service"}',
                        "legendFormat": "{{service}} · {{revision}}",
                        "range": True,
                        "instant": False,
                    }
                ],
            }
        )
    dashboard = {
        "uid": "checkout-lab",
        "title": "Checkout evidence",
        "editable": False,
        "schemaVersion": 39,
        "timezone": "utc",
        "time": {"from": "now-5m", "to": "now"},
        "refresh": "",
        "tags": ["controlled", "recorded"],
        "panels": panels,
        "templating": {
            "list": [
                {
                    "type": "custom",
                    "name": "service",
                    "label": "Service",
                    "query": ",".join(MAP),
                    "multi": False,
                    "includeAll": False,
                    "current": {"text": "shop.gateway", "value": "shop.gateway"},
                    "options": [
                        {
                            "text": label,
                            "value": label,
                            "selected": label == "shop.gateway",
                        }
                        for label in MAP
                    ],
                }
            ]
        },
    }
    (root / "views/checkout.json").write_text(json.dumps(dashboard))


def settings(port: int, password: str, key: str):
    return f"""[server]
http_addr = 127.0.0.1
http_port = {port}
domain = 127.0.0.1
[security]
admin_user = admin
admin_password = {password}
secret_key = {key}
disable_gravatar = true
[auth.anonymous]
enabled = false
[users]
allow_sign_up = false
[analytics]
reporting_enabled = false
check_for_updates = false
check_for_plugin_updates = false
[plugins]
preinstall_disabled = true
preinstall_auto_update = false
public_key_retrieval_disabled = true
[news]
news_feed_enabled = false
[log]
mode = console
level = warn
"""
