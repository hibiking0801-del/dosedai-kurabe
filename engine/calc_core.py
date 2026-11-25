"""tools.js と同じ計算式のPython移植。
記事生成時に『正しい数字』を先に計算して LLM に渡すためのもの(LLMに数字を作らせない)。"""
from __future__ import annotations
import math

def salary_deduction(gross):
    if gross <= 1_900_000: return max(650_000, gross * 0.4 - 100_000)
    if gross <= 3_600_000: return gross * 0.3 + 80_000
    if gross <= 6_600_000: return gross * 0.2 + 440_000
    if gross <= 8_500_000: return gross * 0.1 + 1_100_000
    return 1_950_000

def basic_deduction_it(R, income):
    for b in R["basic_deduction"]["income_tax"]:
        if b["income_upto"] is None or income <= b["income_upto"]:
            return b["amount"]
    return 0

def income_tax(R, taxable):
    taxable = max(0, math.floor(taxable / 1000) * 1000)
    for b in R["income_tax_brackets"]:
        if b["upto"] is None or taxable <= b["upto"]:
            return math.floor((taxable * b["rate"] - b["deduction"]) * (1 + R["reconstruction_surtax"]))
    return 0

def social_insurance(R, annual, age):
    s = R["social_insurance"]; m = annual / 12
    hm, pm = min(m, s["health_cap_monthly"]), min(m, s["pension_cap_monthly"])
    health = hm * s["health_rate_employee"] * 12
    care = hm * s["care_rate_employee"] * 12 if 40 <= age <= 64 else 0
    pension = pm * s["pension_rate_employee"] * 12
    emp = annual * s["employment_rate_employee"]
    return dict(health=health, care=care, pension=pension, emp=emp, total=health + care + pension + emp)

def tedori(R, gross, age=35, dep=0, spouse=False):
    si = social_insurance(R, gross, age)
    income = gross - salary_deduction(gross)
    it = income_tax(R, income - si["total"] - basic_deduction_it(R, income) - dep * 380_000 - (380_000 if spouse else 0))
    trt = income - si["total"] - R["basic_deduction"]["resident_tax"] - dep * 330_000 - (330_000 if spouse else 0)
    rt = math.floor(math.floor(trt / 1000) * 1000 * R["resident_tax"]["rate"]) + R["resident_tax"]["per_capita"] if trt > 0 else 0
    net = gross - si["total"] - it - rt
    return dict(gross=gross, net=net, monthly=net / 12, rate=net / gross, income_tax=it, resident_tax=rt, **si)

def nenkin(R, basic_months=480, kosei_months=456, avg_annual=5_000_000, start=65):
    P = R["pension"]
    basic = P["basic_full_annual"] * min(basic_months, P["basic_months_full"]) / P["basic_months_full"]
    kosei = avg_annual / 12 * P["kosei_coefficient"] * kosei_months
    months = (start - 65) * 12
    mult = 1 + P["deferral_rate_per_month"] * months if months >= 0 else 1 + P["early_rate_per_month"] * months
    total = (basic + kosei) * mult
    be = None
    if months > 0: be = (mult * start - 65) / (mult - 1)
    elif months < 0: be = (65 - mult * start) / (1 - mult)
    return dict(basic=basic, kosei=kosei, total=total, monthly=total / 12, mult=mult, breakeven_age=be)

def loan(principal, annual_rate, years, kind="ganri"):
    r, n = annual_rate / 100 / 12, years * 12
    if r == 0: first = last = principal / n; total = principal
    elif kind == "ganri":
        first = last = principal * r * (1 + r) ** n / ((1 + r) ** n - 1); total = first * n
    else:
        pr = principal / n; first = pr + principal * r; last = pr + pr * r; total = pr * n + principal * r * (n + 1) / 2
    return dict(first=first, last=last, total=total, interest=total - principal)

def taishoku(R, amount, years, disability=False):
    T = R["retirement"]; years = max(1, math.ceil(years))
    ded = max(T["deduction_min"], T["deduction_per_year_upto20"] * years) if years <= 20 else T["deduction_base_over20"] + T["deduction_per_year_over20"] * (years - 20)
    if disability: ded += 1_000_000
    taxable = max(0, math.floor((amount - ded) / 2 / 1000) * 1000)
    it = 0
    for b in R["income_tax_brackets"]:
        if b["upto"] is None or taxable <= b["upto"]:
            it = math.floor((taxable * b["rate"] - b["deduction"]) * (1 + R["reconstruction_surtax"])); break
    rt = math.floor(taxable * R["resident_tax"]["rate"])
    return dict(deduction=ded, taxable=taxable, income_tax=it, resident_tax=rt, net=amount - it - rt)

def yen(v): return f"{round(v):,}円"

def example_table(R, category: str) -> str:
    """カテゴリ別に、記事で使ってよい『計算済みの数字』を Markdown 表で返す"""
    rows = []
    if category == "tedori":
        rows.append("| 年収 | 手取り(年) | 手取り(月) | 手取り率 | 社会保険料計 | 所得税 | 住民税 |\n|---|---|---|---|---|---|---|")
        for g in [3_000_000, 4_000_000, 5_000_000, 6_000_000, 7_000_000, 8_000_000, 10_000_000, 12_000_000, 15_000_000]:
            t = tedori(R, g)
            rows.append(f"| {g//10000}万円 | {yen(t['net'])} | {yen(t['monthly'])} | {t['rate']*100:.1f}% | {yen(t['total'])} | {yen(t['income_tax'])} | {yen(t['resident_tax'])} |")
        rows.append("\n(35歳・扶養なし・協会けんぽ全国平均・標準報酬月額は実額近似。ボーナス込み年収ベース)")
    elif category == "nenkin":
        rows.append("| 平均年収 | 厚生年金加入月数 | 基礎年金(年) | 厚生年金(年) | 合計(年) | 合計(月) |\n|---|---|---|---|---|---|")
        for avg in [3_000_000, 4_000_000, 5_000_000, 6_000_000, 8_000_000]:
            for km in [360, 480]:
                n = nenkin(R, 480, km, avg)
                rows.append(f"| {avg//10000}万円 | {km}か月({km//12}年) | {yen(n['basic'])} | {yen(n['kosei'])} | {yen(n['total'])} | {yen(n['monthly'])} |")
        rows.append("\n| 受給開始 | 増減率 | 年額(平均年収500万・480か月) | 受取総額が65歳開始を上回る/下回る年齢 |\n|---|---|---|---|")
        for s in [60, 62, 65, 68, 70, 75]:
            n = nenkin(R, 480, 480, 5_000_000, s)
            rows.append(f"| {s}歳 | {(n['mult']-1)*100:+.1f}% | {yen(n['total'])} | {('約%.1f歳' % n['breakeven_age']) if n['breakeven_age'] else '—'} |")
    elif category == "loan":
        rows.append("| 借入額 | 金利 | 期間 | 毎月返済(元利均等) | 総返済額 | 利息総額 |\n|---|---|---|---|---|---|")
        for p in [30_000_000, 35_000_000, 40_000_000, 50_000_000]:
            for r in [0.5, 0.8, 1.0, 1.5, 2.0]:
                l = loan(p, r, 35)
                rows.append(f"| {p//10000}万円 | {r}% | 35年 | {yen(l['first'])} | {yen(l['total'])} | {yen(l['interest'])} |")
        for yrs in [20, 25, 30]:
            l = loan(35_000_000, 1.0, yrs)
            rows.append(f"| 3500万円 | 1.0% | {yrs}年 | {yen(l['first'])} | {yen(l['total'])} | {yen(l['interest'])} |")
    elif category == "taishoku":
        rows.append("| 退職金 | 勤続年数 | 退職所得控除 | 課税退職所得 | 所得税 | 住民税 | 手取り |\n|---|---|---|---|---|---|---|")
        for a in [10_000_000, 15_000_000, 20_000_000, 25_000_000, 30_000_000]:
            for y in [10, 20, 30, 38]:
                t = taishoku(R, a, y)
                rows.append(f"| {a//10000}万円 | {y}年 | {yen(t['deduction'])} | {yen(t['taxable'])} | {yen(t['income_tax'])} | {yen(t['resident_tax'])} | {yen(t['net'])} |")
    return "\n".join(rows)
