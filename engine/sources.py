"""公的ソース監視 + トピックキュー生成
- rates.json の _meta.sources に列挙した公式ページを取得し、本文ハッシュを data/source_state.json と比較
- 変化があれば data/pending/<date>-<key>.md に「要確認」メモを書き出し(料率の自動上書きはしない)、
  かつ topics.json に「制度改正の解説」トピックを積む
- 季節トピック(年末調整・確定申告・新年度の料率改定など)もカレンダーから投入
使い方: python engine/sources.py calc
"""
from __future__ import annotations
import hashlib, json, re, sys, datetime
from pathlib import Path
import requests
from common import load_config, vertical_dir, today

UA = {"User-Agent": "Mozilla/5.0 (compatible; site-monitor/1.0)"}

def fetch_hash(url: str) -> str | None:
    try:
        r = requests.get(url, headers=UA, timeout=20)
        r.raise_for_status()
        text = re.sub(r"<script.*?</script>|<style.*?</style>", "", r.text, flags=re.S)
        text = re.sub(r"<[^>]+>", " ", text)
        text = re.sub(r"\s+", " ", text)
        return hashlib.sha256(text.encode("utf-8")).hexdigest()
    except Exception as e:
        print(f"  ! fetch failed {url}: {e}")
        return None

def main(key: str):
    cfg = load_config(key)
    vd = vertical_dir(cfg)
    data = vd / "data"
    import importlib.util
    spec = importlib.util.spec_from_file_location(f"{key}_facts", vd / "facts.py"); facts = importlib.util.module_from_spec(spec); spec.loader.exec_module(facts)
    datasets = {p.stem: json.loads(p.read_text(encoding="utf-8")) for p in data.glob("*.json") if p.stem not in ("tools", "topics", "source_state", "estat_state")}
    meta = next(d["_meta"] for d in datasets.values() if "sources" in d.get("_meta", {}))
    state_p = data / "source_state.json"
    state = json.loads(state_p.read_text(encoding="utf-8")) if state_p.exists() else {}
    topics_p = data / "topics.json"
    topics = json.loads(topics_p.read_text(encoding="utf-8")) if topics_p.exists() else {"queue": [], "done": []}
    existing = {t["title"] for t in topics["queue"]} | set(topics["done"])
    (data / "pending").mkdir(exist_ok=True)

    def push(title, category, tool, priority=5, reason=""):
        if title in existing:
            return
        topics["queue"].append(dict(title=title, category=category, tool=tool, priority=priority, reason=reason, added=today()))
        existing.add(title)

    # 1) 公式ソースの変化検知
    for name, url in meta["sources"].items():
        h = fetch_hash(url)
        if h is None:
            continue
        prev = state.get(url)
        state[url] = h
        if prev and prev != h:
            print(f"  * changed: {name}")
            (data / "pending" / f"{today()}-{name}.md").write_text(
                f"# 要確認: {name} の公式ページが更新されました\n\n{url}\n\nrates.json の該当値を確認し、変更があれば手動で更新して _meta.updated を書き換えてください。\n", encoding="utf-8")
            c, tool = facts.topic_for_source(name)
            push(f"{name}の最新公表値と、読者への影響(速報)", c, tool, priority=1, reason=f"公式ページ更新検知: {url}")
    state_p.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")

    # 2) 季節トピック + エバーグリーン
    m = datetime.date.today().month
    seasonal, evergreen = facts.topics()
    for t, c, tool in seasonal.get(m, []):
        push(t, c, tool, priority=2, reason="季節トピック")
    for t, c, tool in evergreen:
        push(t, c, tool, priority=5, reason="エバーグリーン")
    topics["queue"].sort(key=lambda t: (t["priority"], t["added"]))
    topics_p.write_text(json.dumps(topics, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"queue: {len(topics['queue'])} topics, done: {len(topics['done'])}")

if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "calc")
