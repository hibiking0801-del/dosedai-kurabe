"""自律記事生成パイプライン(品質ゲート付き)
使い方: python engine/generate.py calc [--max N] [--dry-run]

設計方針
- 数字は LLM に作らせない: calc_core で計算した表を渡し、その数字だけを使わせる
- 出典は公的機関ドメインのみ許可(それ以外はゲートで落とす)
- 1回の実行で生成するのは少数(デフォルト2本)。量産はGoogleの「大量生成コンテンツの悪用」ポリシーに抵触しうるため
- 生成記事は frontmatter に generated: true / model を残し、後から監査できるようにする
"""
from __future__ import annotations
import argparse, json, re, sys, difflib
from pathlib import Path
from common import load_config, vertical_dir, load_articles, dump_frontmatter, today

ALLOWED_SOURCE_DOMAINS = ("nta.go.jp", "nenkin.go.jp", "mhlw.go.jp", "kyoukaikenpo.or.jp", "e-gov.go.jp", "soumu.go.jp", "jhf.go.jp", "fsa.go.jp", "cao.go.jp", "boj.or.jp", "mof.go.jp")
BANNED_PHRASES = ("必ず得", "確実に儲か", "絶対に", "100%得", "損をしない方法")

SCHEMA = {
    "type": "object",
    "properties": {
        "title": {"type": "string", "description": "検索意図に直接答える32文字以内のタイトル"},
        "description": {"type": "string", "description": "meta description 80〜110文字"},
        "body_markdown": {"type": "string", "description": "本文Markdown。h2/h3見出し、表、箇条書きを使う。h1は含めない"},
        "sources": {"type": "array", "items": {"type": "object", "properties": {"title": {"type": "string"}, "url": {"type": "string"}}, "required": ["title", "url"], "additionalProperties": False}},
        "faq": {"type": "array", "items": {"type": "object", "properties": {"q": {"type": "string"}, "a": {"type": "string"}}, "required": ["q", "a"], "additionalProperties": False}}
    },
    "required": ["title", "description", "body_markdown", "sources", "faq"],
    "additionalProperties": False,
}

SYSTEM = """{persona}

守ること
- 数字は、ユーザーメッセージで渡される「計算済みの数値表」にあるものだけを使う。表にない金額・率を自分で計算したり推定したりしない。制度の数値(控除額・税率など)も渡された rates のものだけ使う。
- 冒頭3行以内で結論(読者が知りたい金額の目安)を出す。前置きや一般論で引き延ばさない。
- 他サイトの言い換えではなく、渡された表から読み取れる「差」「傾向」「損益分岐」を具体的に解説する。
- 法改正や年度で変わる数値には「2025年分の制度」など前提を明記する。断定的な投資・節税の助言、誇大表現はしない。
- 出典は公的機関のURLのみ。知らないURLは書かない(渡された sources から選ぶ)。
- 本文は {min_chars}〜{max_chars} 文字。Markdownの h2/h3、表、箇条書きを使い、スマホで読みやすくする。
- 文末に計算ツールへの誘導を1文入れる(リンクはテンプレートが付けるので文言だけ)。"""

def quality_gate(cfg: dict, art: dict, table: str, existing_titles: list[str]) -> list[str]:
    g = cfg["generation"]; errs = []
    body = art["body_markdown"]
    n = len(re.sub(r"\s", "", body))
    if n < g["min_chars"]: errs.append(f"本文が短すぎる({n}文字)")
    if n > g["max_chars"] * 1.3: errs.append(f"本文が長すぎる({n}文字)")
    if not re.search(r"^## ", body, re.M): errs.append("h2見出しがない")
    nums_in_table = set(re.findall(r"\d[\d,]{3,}円", table))
    nums_in_body = set(re.findall(r"\d[\d,]{3,}円", body))
    used = nums_in_body & nums_in_table
    if len(used) < 3: errs.append(f"計算表の数字の利用が少ない({len(used)}個)")
    stray = [x for x in nums_in_body - nums_in_table if int(x[:-1].replace(",", "")) > 50_000]
    if len(stray) > 8: errs.append(f"計算表にない金額が多い: {stray[:5]}")
    for p in BANNED_PHRASES + tuple((cfg.get("guardrails") or {}).get("banned_words", [])):
        if p in body: errs.append(f"禁止表現: {p}")
    if g.get("require_sources"):
        if not art["sources"]: errs.append("出典がない")
        bad = [s["url"] for s in art["sources"] if not any(d in s["url"] for d in ALLOWED_SOURCE_DOMAINS)]
        if bad: errs.append(f"許可外ドメインの出典: {bad}")
    for t in existing_titles:
        if difflib.SequenceMatcher(None, t, art["title"]).ratio() > 0.8: errs.append(f"既存記事と重複: {t}")
    return errs

def call_claude(cfg: dict, user_prompt: str, feedback: str | None = None) -> dict:
    import anthropic
    client = anthropic.Anthropic()
    g = cfg["generation"]
    system = SYSTEM.format(persona=cfg["generation"].get("persona", "あなたは公的統計と制度に詳しい編集者です。"), min_chars=g["min_chars"], max_chars=g["max_chars"])
    messages = [{"role": "user", "content": user_prompt}]
    if feedback:
        messages[0]["content"] += f"\n\n前回の生成は品質ゲートで却下されました。理由: {feedback}\n必ず修正してください。"
    with client.beta.messages.stream(
        model=g["model"], max_tokens=32000,
        betas=["server-side-fallback-2026-07-01"], fallbacks="default",
        output_config={"effort": "high", "format": {"type": "json_schema", "schema": SCHEMA}},
        system=system, messages=messages,
    ) as stream:
        msg = stream.get_final_message()
    if msg.stop_reason == "refusal":
        raise RuntimeError(f"refused: {getattr(msg, 'stop_details', None)}")
    text = next(b.text for b in msg.content if b.type == "text")
    return json.loads(text)

def dry_run_article(topic: dict, table: str) -> dict:
    nums = re.findall(r"\d[\d,]{3,}円", table)[:6]
    body = f"## 結論\n\n{topic['title']}についての試算(ドライラン生成)。例えば {nums[0]} / {nums[1]} / {nums[2]} といった水準です。\n\n{table}\n\n## 計算の前提\n\n2025年分の制度で計算しています。\n\n## まとめ\n\n自分の数字は計算ツールで確認してください。\n" + ("詳細な説明。" * 400)
    return dict(title=topic["title"][:32], description=f"{topic['title']}を最新の制度で試算し、目安と注意点を解説します。", body_markdown=body,
                sources=[{"title": "国税庁 タックスアンサー", "url": "https://www.nta.go.jp/taxes/shiraberu/taxanswer/shotoku/2260.htm"}], faq=[{"q": "概算ですか?", "a": "はい。"}])

def slugify(cfg: dict, topic: dict, existing: set[str]) -> str:
    base = f"{topic['category']}-{today()}"
    s, i = base, 2
    while s in existing: s, i = f"{base}-{i}", i + 1
    return s

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("vertical", nargs="?", default="calc"); ap.add_argument("--max", type=int); ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    cfg = load_config(a.vertical); vd = vertical_dir(cfg); data = vd / "data"
    import importlib.util
    spec = importlib.util.spec_from_file_location(f"{a.vertical}_facts", vd / "facts.py"); facts = importlib.util.module_from_spec(spec); spec.loader.exec_module(facts)
    datasets = {p.stem: json.loads(p.read_text(encoding="utf-8")) for p in data.glob("*.json") if p.stem not in ("tools", "topics", "source_state", "estat_state")}
    meta = next(d["_meta"] for d in datasets.values() if "sources" in d.get("_meta", {}))
    topics_p = data / "topics.json"
    topics = json.loads(topics_p.read_text(encoding="utf-8")) if topics_p.exists() else {"queue": [], "done": []}
    if not topics["queue"]:
        print("queue is empty — run sources.py first"); return
    existing = load_articles(cfg); existing_titles = [x["title"] for x in existing]; existing_slugs = {x["slug"] for x in existing}
    n_max = a.max or cfg["generation"]["articles_per_run"]
    produced = 0
    for topic in list(topics["queue"]):
        if produced >= n_max: break
        table = facts.example_table(datasets, topic["category"])
        srcs = "\n".join(f"- {k}: {u}" for k, u in meta["sources"].items())
        prompt = (f"テーマ: {topic['title']}\nカテゴリ: {topic['category']}\n選定理由: {topic.get('reason','')}\n\n"
                  f"## 使ってよい計算済みの数値表(これ以外の金額を書かない)\n{table}\n\n"
                  f"## 前提となる制度・統計の注記\n{facts.context_note(datasets)}\n\n"
                  f"## 使ってよい出典\n{srcs}\n\n既存記事タイトル(重複を避ける): {existing_titles[:30]}")
        art, errs = None, []
        for attempt in range(2):
            try:
                art = dry_run_article(topic, table) if a.dry_run else call_claude(cfg, prompt, feedback="; ".join(errs) if errs else None)
            except Exception as e:
                print(f"  ! generation failed: {e}"); art = None; break
            errs = quality_gate(cfg, art, table, existing_titles)
            if not errs: break
            print(f"  gate rejected (attempt {attempt+1}): {errs}")
        if art is None or errs:
            print(f"  skip: {topic['title']}"); continue
        slug = slugify(cfg, topic, existing_slugs); existing_slugs.add(slug)
        meta = dict(title=art["title"], description=art["description"], date=today(), updated=today(), category=topic["category"], tool=topic.get("tool", ""),
                    sources=art["sources"], generated=True, model="dry-run" if a.dry_run else cfg["generation"]["model"], topic=topic["title"])
        body = art["body_markdown"]
        if art.get("faq"):
            body += "\n\n## よくある質問\n\n" + "\n\n".join(f"**Q. {f['q']}**\n\n{f['a']}" for f in art["faq"])
        (vd / "content" / f"{slug}.md").write_text(dump_frontmatter(meta, body), encoding="utf-8")
        topics["queue"].remove(topic); topics["done"].append(topic["title"]); existing_titles.append(art["title"])
        produced += 1
        print(f"  + {slug}: {art['title']}")
    topics_p.write_text(json.dumps(topics, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"produced {produced} article(s)")

if __name__ == "__main__":
    main()
