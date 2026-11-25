"""calc バーティカルの『正しい数字』供給とトピック定義"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "engine"))
from calc_core import example_table as _ex

SEASONAL = {  # month → (topic, category, tool)
    1: [("1月の給与明細で手取りが変わる理由(住民税・社会保険料の切替タイミング)", "tedori", "tedori")],
    2: [("確定申告で会社員が還付を受けられるケースまとめ", "tedori", "tedori")],
    3: [("4月からの健康保険料率・介護保険料率の改定が手取りに与える影響", "tedori", "tedori")],
    4: [("新年度の年金額改定: 今年の老齢基礎年金の満額と改定率", "nenkin", "nenkin")],
    5: [("住民税決定通知書の読み方と手取りへの反映", "tedori", "tedori")],
    6: [("ボーナスの手取り計算: 賞与にかかる社会保険料と所得税", "tedori", "tedori")],
    7: [("住宅ローン金利の見通しと固定・変動の選び方", "loan", "loan")],
    9: [("厚生年金の標準報酬月額の定時決定(算定基礎届)で手取りが変わる仕組み", "tedori", "tedori")],
    10: [("年末調整の準備: 控除証明書と手取りへの影響", "tedori", "tedori")],
    11: [("退職金の受け取り方(一時金・年金)で手取りはどう変わるか", "taishoku", "taishoku")],
    12: [("年末調整の還付金はいつ・いくら? 計算の仕組み", "tedori", "tedori")],
}

EVERGREEN = [
    ("年収別 手取り早見表(300万〜1,500万円)と手取り率の推移", "tedori", "tedori"),
    ("月給30万円の手取りはいくら? 内訳と増やす方法", "tedori", "tedori"),
    ("年収500万円・600万円・700万円の手取りと税負担の違い", "tedori", "tedori"),
    ("厚生年金は平均年収いくらで月いくらもらえる? 早見表", "nenkin", "nenkin"),
    ("年金の繰下げ受給は何歳まで生きれば得か: 損益分岐年齢の計算", "nenkin", "nenkin"),
    ("国民年金の未納期間があると年金はいくら減る?", "nenkin", "nenkin"),
    ("住宅ローン3,000万円・35年の毎月返済額と総返済額(金利別)", "loan", "loan"),
    ("繰上げ返済は期間短縮型と返済額軽減型のどちらが得か", "loan", "loan"),
    ("住宅ローンは年収の何倍まで? 返済負担率の目安", "loan", "loan"),
    ("退職金2,000万円の手取りはいくら? 勤続年数別の税額", "taishoku", "taishoku"),
    ("退職金にかかる税金の計算方法と退職所得控除の早見表", "taishoku", "taishoku"),
    ("iDeCoの一時金受取と退職金の受取時期をずらすと税金はどう変わる?", "taishoku", "taishoku"),
]


def example_table(datasets, category):
    return _ex(datasets["rates"], category)

def context_note(datasets):
    r = datasets["rates"]
    import json
    return f"{r['_meta']['effective_year']}年分の制度。" + json.dumps({k: v for k, v in r.items() if k != "_meta"}, ensure_ascii=False)

def topics():
    return SEASONAL, EVERGREEN

def topic_for_source(name):
    return ("nenkin", "nenkin") if "年金" in name else ("tedori", "tedori")
