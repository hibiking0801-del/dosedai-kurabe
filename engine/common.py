"""共通: 設定ロード・frontmatter付きMarkdownの読み書き"""
from __future__ import annotations
import json, os, re, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

def load_config(key: str) -> dict:
    return json.loads((ROOT / "config" / f"{key}.json").read_text(encoding="utf-8"))

def vertical_dir(cfg: dict) -> Path:
    return ROOT / "verticals" / cfg["key"]

_FM = re.compile(r"^---\s*\n(.*?)\n---\s*\n", re.S)

def parse_frontmatter(text: str) -> tuple[dict, str]:
    m = _FM.match(text)
    if not m:
        return {}, text
    meta = {}
    for line in m.group(1).splitlines():
        if ":" not in line:
            continue
        k, v = line.split(":", 1)
        v = v.strip()
        if v.startswith("[") and v.endswith("]"):
            try:
                v = json.loads(v)
            except Exception:
                v = [x.strip().strip('"') for x in v[1:-1].split(",") if x.strip()]
        elif v.startswith('"') and v.endswith('"'):
            v = v[1:-1]
        meta[k.strip()] = v
    return meta, text[m.end():]

def dump_frontmatter(meta: dict, body: str) -> str:
    lines = ["---"]
    for k, v in meta.items():
        if isinstance(v, (list, dict)):
            lines.append(f"{k}: {json.dumps(v, ensure_ascii=False)}")
        else:
            lines.append(f'{k}: "{v}"' if isinstance(v, str) and (":" in v or '"' in v or v == "") else f"{k}: {v}")
    lines.append("---")
    return "\n".join(lines) + "\n\n" + body.strip() + "\n"

def load_articles(cfg: dict) -> list[dict]:
    out = []
    for p in sorted((vertical_dir(cfg) / "content").glob("*.md")):
        meta, body = parse_frontmatter(p.read_text(encoding="utf-8"))
        if meta.get("draft") in (True, "true"):
            continue
        meta["slug"] = meta.get("slug") or p.stem
        meta["body"] = body
        meta["path"] = str(p)
        out.append(meta)
    out.sort(key=lambda a: a.get("date", ""), reverse=True)
    return out

def today() -> str:
    return datetime.date.today().isoformat()
