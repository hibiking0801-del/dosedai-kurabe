"""ビルド後ガード: 倫理と収益を壊す設計をビルド時に止める。
1. 侮蔑・煽りの禁止語がHTMLに出ていない
2. アフィリエイトは許可カテゴリのみ。リンクは rel="sponsored" かつ PR ラベル付き
3. noindex ページ(シェア用など)には広告タグもAdSenseスクリプトも置かない(低価値ページへの広告配置を避ける)
4. 広告が診断ツールやシェアボタンの内側に入っていない(誤クリック誘発の防止)
5. シェア用URLに年収・貯金の実額が入っていない(バケットのみ)
6. シェアの『上位◯%以内』は実際の順位より必ず控えめ(切り上げ)
"""
from __future__ import annotations
import re, sys
from pathlib import Path

def bucket_of(top_pct: float, buckets: list[int]):
    """実際の上位% → シェアで名乗れる最小のバケット(必ず top_pct 以上)。50%超は None"""
    for b in buckets:
        if top_pct <= b: return b
    return None

def interactive_blocks(html: str):
    """class が tool / vs / share の div の [開始, 終了) を、div の入れ子を数えて返す"""
    out = []
    for m in re.finditer(r'<div class="(?:tool|vs|share)\b[^"]*"', html):
        depth, i = 0, m.start()
        for t in re.finditer(r"<div\b|</div>", html[m.start():]):
            depth += 1 if t.group(0) == "<div" else -1
            if depth == 0: out.append((m.start(), m.start() + t.end())); break
    return out

def check(cfg: dict, out: Path) -> list[str]:
    g = cfg.get("guardrails")
    if not g: return []
    errs = []
    # 6. バケット丸めの単体テスト
    for t in (0.4, 1.0, 1.01, 9.9, 10.0, 10.2, 31.0, 50.0):
        b = bucket_of(t, g["share_buckets"])
        if b is not None and b < t: errs.append(f"bucket rounding claims more than reality: {t}→{b}")
    if bucket_of(50.1, g["share_buckets"]) is not None: errs.append("bucket for >50% must be None")
    # 2. アフィリ設定(対象者の条件があるカテゴリは、その条件の宣言を必須にする)
    for k, a in (cfg.get("affiliates") or {}).items():
        need = (g.get("audience_rules") or {}).get(a.get("category"))
        if need and a.get("audience") != need: errs.append(f"affiliate {k}: category {a.get('category')} must declare audience={need}")
        if a.get("category") in g["affiliate_blocked_categories"]: errs.append(f"affiliate {k}: blocked category {a['category']}")
        if a.get("url") and a.get("category") not in g["affiliate_allowed_categories"]: errs.append(f"affiliate {k}: category not allowed")
    client = (cfg.get("adsense") or {}).get("client") or ""
    if client:
        if not re.fullmatch(r"ca-pub-\d{16}", client): errs.append(f"adsense.client looks wrong: {client}")
        op = cfg.get("operator") or {}
        if not op.get("name") or not (op.get("email") or op.get("form_url")): errs.append("AdSense を有効にする前に operator(運営者名・連絡先)を設定してください")
        for need in ("privacy", "about", "contact"):
            if not (out / need / "index.html").exists(): errs.append(f"required page missing: /{need}/")
        for p in (out / "privacy", out / "about", out / "contact"):
            f = p / "index.html"
            if f.exists() and "【公開前に設定】" in f.read_text(encoding="utf-8"): errs.append(f"/{p.name}/ still has placeholders")
    ga = (cfg.get("analytics") or {}).get("ga4") or ""
    if ga and not re.fullmatch(r"G-[A-Z0-9]{6,12}", ga): errs.append(f"analytics.ga4 looks wrong: {ga}")
    banned = re.compile("|".join(map(re.escape, g["banned_words"])))
    for p in out.rglob("*.html"):
        s = p.read_text(encoding="utf-8"); rel = p.relative_to(out)
        m = banned.search(re.sub(r"<script.*?</script>", "", s, flags=re.S))
        if m: errs.append(f"{rel}: banned word '{m.group(0)}'")
        if 'name="robots" content="noindex' in s and "adsbygoogle" in s: errs.append(f"{rel}: ads on a noindex page")
        for start, end in interactive_blocks(s):
            if "adsbygoogle" in s[start:end]: errs.append(f"{rel}: ad inside tool/share/vs block")
            nxt = s.find("adsbygoogle", end)
            if nxt != -1 and not re.search(r"<h2|<section", s[end:nxt]): errs.append(f"{rel}: ad placed right after an interactive block (needs a heading in between)")
        for a in re.findall(r"<a [^>]*data-aff[^>]*>", s):
            if 'rel="sponsored' not in a: errs.append(f"{rel}: affiliate link without rel=sponsored")
        if str(rel).startswith("s/") and re.search(r"/s/[^\"']*\d{3,}", str(rel)): errs.append(f"{rel}: share URL may contain an amount")
    js = out / "static" / "tools.js"
    if js.exists():
        t = js.read_text(encoding="utf-8")
        if re.search(r"/s/[^`'\"]*\$\{(inc|amt)\}", t): errs.append("tools.js: share URL includes the raw amount")
        if "data-aff" in t and 'rel="sponsored' not in t: errs.append("tools.js: affiliate link without rel=sponsored")
        m = banned.search(t)
        if m: errs.append(f"tools.js: banned word '{m.group(0)}'")
        # クレジットカードの広告は cardBox(上位30%以内の判定)の中でしか出さない
        if "credit_card" in (g.get("audience_rules") or {}):
            body = re.search(r"const cardBox = r => \{(.*?)\n  \};", t, re.S)
            if not body or "r.top <= 30" not in body.group(1): errs.append("tools.js: cardBox must gate on r.top <= 30")
            outside = t.replace(body.group(0), "") if body else t
            if "affBlock('credit_card')" in outside: errs.append("tools.js: credit_card affiliate rendered outside cardBox")
            for m2 in re.finditer(r"cardBox\(", outside):
                line = outside[outside.rfind("\n", 0, m2.start()):outside.find("\n", m2.start())]
                if not re.search(r"r\.top <= (10|30)", line) and "上位1割まで" not in line: errs.append("tools.js: cardBox called outside a top-tier branch")
    return errs

if __name__ == "__main__":
    import json
    sys.path.insert(0, str(Path(__file__).parent)); from common import load_config, ROOT
    key = sys.argv[1] if len(sys.argv) > 1 else "compare"
    e = check(load_config(key), ROOT / "public" / key)
    print("\n".join(e) or "guard: OK"); sys.exit(1 if e else 0)
