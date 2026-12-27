#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""聚合生成 v2ray 专用订阅 v2ray.txt（Base64，仅保留 vmess/vless/ss/trojan）。

来源：
1. 近期更新活跃的公开仓库（按去重优先级排序）
2. 本仓库已有的 base64.txt / byxiaoxi.txt / kooker.jp.txt
"""
from __future__ import annotations

import base64
import json
import re
import sys
import urllib.request
from collections import Counter
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent.parent
OUTPUT = ROOT / "v2ray.txt"
ALLOWED = ("vmess", "vless", "ss", "trojan")

# 近期更新活跃、可直接拉取的公开节点仓库（顺序即去重优先级）
REMOTE_SOURCES = [
    ("haiwanai/free-nodes", "https://raw.githubusercontent.com/haiwanai/free-nodes/main/sub.txt"),
    ("Pawdroid/Free-servers", "https://raw.githubusercontent.com/Pawdroid/Free-servers/main/sub"),
    ("aiboboxx/v2rayfree", "https://raw.githubusercontent.com/aiboboxx/v2rayfree/main/sub"),
    ("snakem982/proxypool", "https://raw.githubusercontent.com/snakem982/proxypool/main/source/v2ray-2.txt"),
    ("awesome-vpn/awesome-vpn", "https://raw.githubusercontent.com/awesome-vpn/awesome-vpn/master/all"),
    ("ermaozi/get_subscribe", "https://raw.githubusercontent.com/ermaozi/get_subscribe/main/subscribe/v2ray.txt"),
]

LOCAL_SOURCES = ["base64.txt", "byxiaoxi.txt", "kooker.jp.txt"]


def fetch(url: str) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": "v2ray-sub-builder/1.0"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return resp.read().decode("utf-8", "ignore")


def decode_text(text: str) -> str:
    text = text.lstrip("\ufeff").strip()
    if "://" in text[:4000]:
        return text
    compact = "".join(text.split())
    if not compact:
        return text
    try:
        decoded = base64.b64decode(compact + "=" * (-len(compact) % 4), validate=False).decode(
            "utf-8", "ignore"
        )
        return decoded if "://" in decoded else text
    except Exception:
        return text


def is_valid_host(host: str) -> bool:
    if not host:
        return False
    h = host.strip().strip("[]").lower()
    if h in {"localhost", "0.0.0.0", "127.0.0.1", "::1"}:
        return False
    if h.startswith("127.") or h.startswith("10.") or h.startswith("192.168."):
        return False
    if h.startswith("172."):
        parts = h.split(".")
        if len(parts) >= 2 and parts[1].isdigit() and 16 <= int(parts[1]) <= 31:
            return False
    return True


def normalize_line(line: str):
    uri = line.strip()
    if not uri or uri.startswith("#") or len(uri) > 4096 or any(c.isspace() for c in uri):
        return None, None
    m = re.match(r"^([a-zA-Z0-9]+)://", uri)
    if not m:
        return None, None
    scheme = m.group(1).lower()
    if scheme not in ALLOWED:
        return None, None

    if scheme == "vmess":
        raw = uri[len("vmess://"):].split("#", 1)[0]
        try:
            obj = json.loads(base64.b64decode(raw + "=" * (-len(raw) % 4)).decode("utf-8", "ignore"))
            if not isinstance(obj, dict):
                return None, None
            host = str(obj.get("add", ""))
            port = int(obj.get("port", 0))
            if not obj.get("id") or not is_valid_host(host) or not (1 <= port <= 65535):
                return None, None
            core = {k: v for k, v in obj.items() if k != "ps"}
            key = "vmess://" + json.dumps(core, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
            return key, uri
        except Exception:
            return None, None

    base = uri.split("#", 1)[0]
    if len(base) < 15:
        return None, None
    try:
        parts = urlsplit(base)
        host = parts.hostname or ""
        if host and not is_valid_host(host):
            return None, None
        if parts.port is not None and not (1 <= parts.port <= 65535):
            return None, None
    except Exception:
        return None, None
    if scheme in ("vless", "trojan") and "@" not in base:
        return None, None
    return base, uri


def ingest(label: str, text: str, seen: set, nodes: list, stats: Counter):
    text = decode_text(text)
    added = 0
    for line in text.splitlines():
        key, uri = normalize_line(line)
        if not key or key in seen:
            continue
        seen.add(key)
        nodes.append(uri)
        stats[key.split("://", 1)[0]] += 1
        added += 1
    print(f"[source] {label}: +{added}")


def main() -> int:
    seen = set()
    nodes = []
    stats = Counter()

    for label, url in REMOTE_SOURCES:
        try:
            ingest(label, fetch(url), seen, nodes, stats)
        except Exception as exc:
            print(f"[warn] remote {label}: {exc}", file=sys.stderr)

    for name in LOCAL_SOURCES:
        path = ROOT / name
        if not path.exists():
            print(f"[warn] missing local {name}", file=sys.stderr)
            continue
        try:
            ingest(name, path.read_text(encoding="utf-8", errors="ignore"), seen, nodes, stats)
        except Exception as exc:
            print(f"[warn] {name}: {exc}", file=sys.stderr)

    if not nodes:
        print("no valid nodes generated", file=sys.stderr)
        return 1

    payload = "\n".join(nodes) + "\n"
    OUTPUT.write_text(base64.b64encode(payload.encode("utf-8")).decode("ascii") + "\n", encoding="utf-8")
    print(f"[done] v2ray.txt: {len(nodes)} nodes; protocols={dict(stats)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())