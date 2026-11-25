"""e-Stat 連携: 賃金構造基本統計調査(政府統計コード 00450091)の公開Excelを取得・差分検知・正規化する。

APIキー(appId)は不要。e-Stat の「ファイル」一覧ページを読み、表題で目的の表を特定して
file-download (fileKind=4 = Excel) から取得する。
- 一覧から最新年の表を自動発見 → statInfId と公開日を data/estat_state.json と比較 → 変化時のみ再取得
- 生ファイルは .cache/estat/ に置く(git管理外)。正規化結果だけを data/estat_*.json に書く
- 新しい年の公表を検知したら data/pending/ にメモを残し、topics に速報トピックを積む

使い方: python engine/estat.py compare [--force]
"""
from __future__ import annotations
import argparse, html, json, re, sys, time
from pathlib import Path
import requests
from common import ROOT, load_config, vertical_dir, today

BASE = "https://www.e-stat.go.jp"
TOUKEI, TSTAT = "00450091", "000001011429"   # 賃金構造基本統計調査
UA = {"User-Agent": "Mozilla/5.0 (compatible; dosedai-kurabe-bot/1.0; +https://example.com/about/)"}
CACHE = ROOT / ".cache" / "estat"

# 取得対象: (key, 一覧のグループ名, 表題の正規表現)
TARGETS = [
    ("pref_age", "都道府県別", r"都道府県、年齢階級別きまって支給する現金給与額、所定内給与額及び年間賞与その他特別給与額\s+[^（(]"),
    ("job_age", "職種", r"職種（小分類）、年齢階級別きまって支給する現金給与額"),
    ("ind_age", "産業大分類", r"学歴、年齢階級別きまって支給する現金給与額.*産業計・産業別"),
]

# 職種(小分類)→ジャンル。日本標準職業分類の並び順で、各ジャンルの先頭職種を境界にする
JOB_GROUPS = [("管理的職業従事者", "管理職"), ("研究者", "研究・技術(IT含む)"), ("医師", "医療・福祉の専門職"), ("法務従事者", "法務・会計・金融の専門職"),
              ("幼稚園教員，保育教諭", "教育"), ("宗教家", "クリエイティブ・その他専門職"), ("庶務・人事事務員", "事務"), ("販売店員", "販売・営業"),
              ("介護職員（医療・福祉施設等）", "サービス(介護・飲食・美容など)"), ("警備員", "保安(警備など)"), ("農林漁業従事者", "農林漁業"),
              ("製銑・製鋼・非鉄金属製錬従事者", "製造・工場"), ("鉄道運転従事者", "運転・輸送"), ("建設躯体工事従事者", "建設・採掘"), ("船内・沿岸荷役従事者", "運搬・清掃・包装")]

PREFS = [("北海道","hokkaido","北海道"),("青森","aomori","東北"),("岩手","iwate","東北"),("宮城","miyagi","東北"),("秋田","akita","東北"),("山形","yamagata","東北"),("福島","fukushima","東北"),
 ("茨城","ibaraki","関東"),("栃木","tochigi","関東"),("群馬","gunma","関東"),("埼玉","saitama","関東"),("千葉","chiba","関東"),("東京","tokyo","関東"),("神奈川","kanagawa","関東"),
 ("新潟","niigata","中部"),("富山","toyama","中部"),("石川","ishikawa","中部"),("福井","fukui","中部"),("山梨","yamanashi","中部"),("長野","nagano","中部"),("岐阜","gifu","中部"),("静岡","shizuoka","中部"),("愛知","aichi","中部"),
 ("三重","mie","近畿"),("滋賀","shiga","近畿"),("京都","kyoto","近畿"),("大阪","osaka","近畿"),("兵庫","hyogo","近畿"),("奈良","nara","近畿"),("和歌山","wakayama","近畿"),
 ("鳥取","tottori","中国"),("島根","shimane","中国"),("岡山","okayama","中国"),("広島","hiroshima","中国"),("山口","yamaguchi","中国"),
 ("徳島","tokushima","四国"),("香川","kagawa","四国"),("愛媛","ehime","四国"),("高知","kochi","四国"),
 ("福岡","fukuoka","九州・沖縄"),("佐賀","saga","九州・沖縄"),("長崎","nagasaki","九州・沖縄"),("熊本","kumamoto","九州・沖縄"),("大分","oita","九州・沖縄"),("宮崎","miyazaki","九州・沖縄"),("鹿児島","kagoshima","九州・沖縄"),("沖縄","okinawa","九州・沖縄")]
FULL = {"北海道": "北海道", "東京": "東京都", "大阪": "大阪府", "京都": "京都府"}
full_name = lambda s: FULL.get(s, s + "県")

AGE_LABELS = ["〜19歳", "20〜24歳", "25〜29歳", "30〜34歳", "35〜39歳", "40〜44歳", "45〜49歳", "50〜54歳", "55〜59歳", "60〜64歳", "65〜69歳", "70歳〜"]
SIZES = ["計", "1000人以上", "100〜999人", "10〜99人"]
# Excel の列: C=区分, 各企業規模ブロック8列 [年齢, 勤続, 所定内時間, 超過時間, きまって, 所定内, 賞与, 労働者数(十人)]
BLOCK_START, BLOCK_W = 3, 8

def get(url, **kw):
    for i in range(3):
        try:
            r = requests.get(url, headers=UA, timeout=60, **kw); r.raise_for_status(); return r
        except Exception as e:
            if i == 2: raise
            time.sleep(3 * (i + 1))

# ---------- 発見 ----------
def group_links():
    """トップ一覧から (グループ名, URL, 公開日) を集める"""
    s = get(f"{BASE}/stat-search/files?page=1&toukei={TOUKEI}&tstat={TSTAT}").text
    out = []
    for m in re.finditer(r'href="(/stat-search/files\?[^"]*tclass3=\d+[^"]*)"[^>]*>(.*?)</a>', s, re.S):
        label = re.sub(r"<[^>]+>|&nbsp;|\s+", " ", m.group(2)); label = html.unescape(label).strip()
        name = label.split("[")[0].strip(); date = (re.findall(r"(\d{4}-\d{2}(?:-\d{2})?)", label) or [""])[0]
        out.append((name, BASE + html.unescape(m.group(1)), date))
    return out

def list_items(url):
    s = get(url).text; items = []
    for blk in re.findall(r'<article class="stat-dataset_list-item".*?</article>', s, re.S):
        t = html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", blk))).strip()
        ids = re.findall(r"statInfId=(\d+)", blk)
        if not ids: continue
        year = (re.findall(r"調査年月\s*(\d{4})年", t) or [""])[0]; pub = (re.findall(r"公開（更新）日\s*([\d-]+)", t) or [""])[0]
        items.append(dict(statInfId=ids[0], title=t, year=year, published=pub))
    return items

def discover():
    """各ターゲットについて、最新の調査年の表(複数ファイル可)を返す"""
    groups = group_links(); found = {}
    for key, gname, pat in TARGETS:
        cands = sorted([g for g in groups if g[0] == gname], key=lambda g: g[2], reverse=True)
        for _, url, _ in cands[:6]:
            items = [it for it in list_items(url) if re.search(pat, it["title"])]
            if items:
                y = max(it["year"] for it in items)
                found[key] = [it for it in items if it["year"] == y]; break
        print(f"  {key}: {len(found.get(key, []))} file(s), year={found[key][0]['year'] if key in found else '?'}")
    return found

def download(it, force=False):
    CACHE.mkdir(parents=True, exist_ok=True)
    p = CACHE / f"{it['statInfId']}.xlsx"
    if force or not p.exists():
        r = get(f"{BASE}/stat-search/file-download", params={"statInfId": it["statInfId"], "fileKind": 4})
        if r.content[:2] != b"PK": raise RuntimeError(f"not an xlsx: {it['statInfId']}")
        p.write_bytes(r.content); time.sleep(1.0)   # e-Stat に優しく
    return p

# ---------- 正規化 ----------
def num(v):
    return float(v) if isinstance(v, (int, float)) else None

def age_index(label):
    s = re.sub(r"[\s　]", "", str(label or "")).translate(str.maketrans("０１２３４５６７８９～", "0123456789〜"))
    for i, pat in enumerate(["〜19歳", "20〜24歳", "25〜29歳", "30〜34歳", "35〜39歳", "40〜44歳", "45〜49歳", "50〜54歳", "55〜59歳", "60〜64歳", "65〜69歳", "70歳〜"]):
        if s == pat: return i
    return None

def read_block(row, b):
    c = BLOCK_START + b * BLOCK_W
    v = [num(x) for x in row[c:c + BLOCK_W]]
    if v[4] is None: return None
    return {"kimatte": v[4], "shoteinai": v[5], "bonus": v[6], "workers10": v[7], "annual": round(v[4] * 12 + (v[6] or 0), 1),
            "hours": v[2], "overtime": v[3]}   # 6月の所定内実労働時間・超過実労働時間(=残業時間, 月)

def parse_pref_sheet(ws):
    """産業計シート → {gender: [ {size: rec} ×年齢階級 ], gender_total: ...}"""
    out, g = {}, None
    for row in ws.iter_rows(min_row=12, values_only=True):
        lab = str(row[2] or "").replace("　", " ").strip()
        if lab in ("男 女 計", "男女計") or lab.replace(" ", "") == "男女計": g = "all"
        elif lab == "男": g = "male"
        elif lab == "女": g = "female"
        if g is None: continue
        ai = age_index(lab)
        recs = {SIZES[b]: read_block(row, b) for b in range(4)}
        if ai is None and lab.replace(" ", "") in ("男女計", "男", "女"):
            out.setdefault(g, {"total": recs, "ages": [None] * 12})
        elif ai is not None and g in out:
            out[g]["ages"][ai] = recs
    return out

def parse_pref(paths):
    import openpyxl
    data = {}
    for p in paths:
        wb = openpyxl.load_workbook(p, read_only=True, data_only=True)
        for ws in wb.worksheets:
            m = re.match(r"[（(](.+?)[）)]産業計$", ws.title)
            if m: data[m.group(1)] = parse_pref_sheet(ws)
        wb.close()
    return data

def parse_job(path):
    import openpyxl
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True); ws = wb.worksheets[0]
    jobs, cur = [], None
    for row in ws.iter_rows(min_row=12, values_only=True):
        lab = str(row[1] or row[0] or "").strip()
        ai = age_index(lab)
        if lab and ai is None and not lab.startswith("注"):
            cur = {"name": lab, "total": {SIZES[b]: read_block(row, b) for b in range(4)}, "ages": [None] * 12}; jobs.append(cur)
        elif ai is not None and cur:
            cur["ages"][ai] = {SIZES[b]: read_block(row, b) for b in range(4)}
    wb.close()
    starts = {n: g for n, g in JOB_GROUPS}; cur_g = None
    for j in jobs:
        cur_g = starts.get(j["name"], cur_g); j["group"] = cur_g or "その他"
    return jobs

def parse_ind(path):
    """産業別第1表: シート=産業、行ブロック=性×学歴 → {industry: {gender: {"計"|"大学": ages[12]}}}"""
    import openpyxl
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True); out = []
    for ws in wb.worksheets:
        if ws.title.startswith("(民"): continue
        name = re.sub(r"^[Ａ-Ｚ]", "", ws.title).replace("(", "（").replace(")", "）")
        data, g, edu = {}, None, None
        for row in ws.iter_rows(min_row=13, values_only=True):
            lab = str(row[2] or "").replace("　", "").replace("\n", "").replace(" ", "")
            if not lab: continue
            m = re.match(r"^(男女計|男|女)?(学歴計|大学|中学|高校|専門学校|高専・短大|大学院|不明)$", lab)
            if m:
                g = {"男女計": "all", "男": "male", "女": "female"}.get(m.group(1), g); edu = m.group(2)
                if edu in ("学歴計", "大学"):
                    data.setdefault(g, {})[edu] = {"total": read_block(row, 0), "ages": [None] * 12}
                continue
            ai = age_index(lab)
            if ai is not None and edu in ("学歴計", "大学") and g in data:
                data[g][edu]["ages"][ai] = read_block(row, 0)
        out.append({"name": "産業計" if name == "産業計" else name, "code": ws.title[0] if ws.title[0] != "産" else "", "data": data})
    wb.close()
    return out

def slugify(name, used):
    try:
        import pykakasi
        k = pykakasi.kakasi(); s = "-".join(x["hepburn"] for x in k.convert(name))
    except Exception:
        s = ""
    s = re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")[:48] or "job"
    base, i = s, 2
    while s in used: s, i = f"{base}-{i}", i + 1
    used.add(s); return s

def national_from_prefs(pref):
    """労働者数で加重平均した全国値(年齢×性別×規模計)"""
    nat = {}
    for g in ("all", "male", "female"):
        ages = []
        for ai in range(12):
            w = k = b = 0.0
            for p in pref.values():
                r = (p.get(g, {}).get("ages") or [None] * 12)[ai]
                r = r and r.get("計")
                if r and r["workers10"]:
                    w += r["workers10"]; k += r["kimatte"] * r["workers10"]; b += (r["bonus"] or 0) * r["workers10"]
            ages.append({"kimatte": round(k / w, 1), "bonus": round(b / w, 1), "annual": round((k / w) * 12 + b / w, 1), "workers10": w} if w else None)
        nat[g] = ages
    return nat

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("vertical", nargs="?", default="compare"); ap.add_argument("--force", action="store_true"); ap.add_argument("--reparse", action="store_true", help="キャッシュ済みファイルから再変換")
    a = ap.parse_args()
    cfg = load_config(a.vertical); data = vertical_dir(cfg) / "data"
    state_p = data / "estat_state.json"; state = json.loads(state_p.read_text(encoding="utf-8")) if state_p.exists() else {}
    found = discover()
    changed = [k for k, its in found.items() if a.force or a.reparse or sorted((i["statInfId"], i["published"]) for i in its) != sorted(tuple(x) for x in state.get(k, {}).get("files", []))]
    if not changed:
        print("e-Stat: no change"); return
    print(f"e-Stat: updating {changed}")
    if "pref_age" in changed:
        its = found["pref_age"]; paths = [download(i, a.force) for i in its]
        pref = parse_pref(paths)
        missing = [p[0] for p in PREFS if p[0] not in pref]
        if missing: raise RuntimeError(f"missing prefectures: {missing}")
        out = {"_meta": {"source": "厚生労働省 賃金構造基本統計調査 都道府県別第1表(e-Stat)", "year": its[0]["year"], "published": its[0]["published"], "fetched": today(),
                         "unit": "千円(月額)/千円(年間賞与)/十人(労働者数)。annual=きまって支給×12+年間賞与(推計年収)", "ages": AGE_LABELS, "sizes": SIZES,
                         "url": f"{BASE}/stat-search/files?page=1&toukei={TOUKEI}&tstat={TSTAT}"},
               "prefs": [{"short": s, "name": full_name(s), "slug": slug, "region": reg, "data": pref[s]} for s, slug, reg in PREFS],
               "national": national_from_prefs(pref)}
        (data / "estat_pref.json").write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
        print(f"  pref_age: {len(pref)} prefectures")
    if "job_age" in changed:
        it = found["job_age"][0]; jobs = parse_job(download(it, a.force)); used = set()
        for j in jobs: j["slug"] = slugify(j["name"], used)
        out = {"_meta": {"source": "厚生労働省 賃金構造基本統計調査 職種第5表(e-Stat)", "year": it["year"], "published": it["published"], "fetched": today(),
                         "unit": "同上。男女計", "ages": AGE_LABELS, "sizes": SIZES, "url": f"{BASE}/stat-search/files?page=1&toukei={TOUKEI}&tstat={TSTAT}"}, "jobs": jobs}
        if not jobs: raise RuntimeError("job_age: parsed 0 occupations")
        (data / "estat_job.json").write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
        print(f"  job_age: {len(jobs)} occupations")
    if "ind_age" in changed:
        it = found["ind_age"][0]; inds = parse_ind(download(it, a.force))
        if len(inds) < 10: raise RuntimeError("ind_age: too few industries")
        used = set()
        for x in inds: x["slug"] = "all" if x["name"] == "産業計" else slugify(x["name"], used)
        out = {"_meta": {"source": "厚生労働省 賃金構造基本統計調査 産業大分類 第1表(e-Stat)", "year": it["year"], "published": it["published"], "fetched": today(),
                         "unit": "時間は6月分の月間実労働時間。overtime=超過実労働時間数(残業時間の目安)", "ages": AGE_LABELS, "url": f"{BASE}/stat-search/files?page=1&toukei={TOUKEI}&tstat={TSTAT}"}, "industries": inds}
        (data / "estat_ind.json").write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
        print(f"  ind_age: {len(inds)} industries")
    # 状態保存 + 新年度公表の通知
    for k in changed:
        prev_year = state.get(k, {}).get("year")
        state[k] = {"year": found[k][0]["year"], "files": [[i["statInfId"], i["published"]] for i in found[k]], "checked": today()}
        if prev_year and prev_year != found[k][0]["year"]:
            (data / "pending").mkdir(exist_ok=True)
            (data / "pending" / f"{today()}-estat-{k}.md").write_text(f"# e-Stat: {k} が {found[k][0]['year']}年調査に更新されました\n\n記事内の年号・比較表現を確認してください。\n", encoding="utf-8")
            tp = data / "topics.json"; t = json.loads(tp.read_text(encoding="utf-8")) if tp.exists() else {"queue": [], "done": []}
            title = f"{found[k][0]['year']}年 賃金構造基本統計調査: {'都道府県別' if k == 'pref_age' else '職種別'}の20代・30代の年収(速報)"
            if title not in t["done"] and all(q["title"] != title for q in t["queue"]):
                t["queue"].insert(0, dict(title=title, category="pref" if k == "pref_age" else "job", tool="income", priority=1, reason="e-Stat 新年度公表", added=today()))
                tp.write_text(json.dumps(t, ensure_ascii=False, indent=1), encoding="utf-8")
    state_p.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")

if __name__ == "__main__":
    main()
