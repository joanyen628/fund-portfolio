"""發布前最後一關：確認準備發布的內容完整，而且沒有比線上版本少太多。不通過就以 1 結束，不存檔、不部署。

用法：python scripts/validate_data.py
（先跑過 tools/build_site.py。比對對象是 origin/main 已存的資料，沒有就用 HEAD。）

新資料採不採用由 tools/collect.py 先判斷，這裡只擋漏網的整體異常：
- data/、docs/ 的 JSON 能否解析、runs.json 記錄的檔案是否存在、網頁引用的檔案是否存在
- 網頁內每檔基金都有名稱與配置、沒有 NaN
- 總檔數低於線上版本的 90%，或任何一個資產類別歸零（只跟同一個級別範圍比）
環境變數 ACCEPT=true：人工放行，不比總檔數；類別歸零仍會擋。
"""
import json
import os
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REPORT = ROOT / "validate_report.txt"  # 失敗原因，alert.py 會放進 Issue；不進版本庫
sys.path.insert(0, str(ROOT))
import config  # noqa: E402


def no_nan(x):
    raise ValueError(f"含有 {x}")


def page_funds(text):
    """網頁內嵌的基金資料。"""
    return json.loads(text.split("const DATA = ", 1)[1].split(";\n", 1)[0], parse_constant=no_nan)["funds"]


def compare(new, old, limit, accept=False):
    """new、old：{資產類別: 檔數}。回傳問題清單。"""
    bad = [f"「{k}」由 {n} 檔變成 0 檔" for k, n in old.items() if n and not new.get(k)]
    a, b = sum(old.values()), sum(new.values())
    if not accept and b < (1 - limit / 100) * a:
        bad.append(f"總檔數由 {a} 變成 {b}，減少超過 {limit}%")
    return bad


def published(path):
    """線上版本（已存進 main 的）檔案內容；第一次建立時沒有，回傳 None。"""
    for ref in ("origin/main", "HEAD"):
        r = subprocess.run(["git", "show", f"{ref}:{path}"], cwd=ROOT, capture_output=True)
        if r.returncode == 0:
            return r.stdout.decode("utf-8")
    return None


def files(root=ROOT):
    """JSON 都能解析；記錄的檔案與網頁連到的站內檔案都存在。"""
    bad = []
    for p in sorted([*(root / "data").glob("*.json"), *(root / "docs").glob("*.json")]):
        try:
            json.loads(p.read_text("utf-8"), parse_constant=no_nan)
        except ValueError as e:
            bad.append(f"{p.relative_to(root)} 不是有效的 JSON：{e}")
    if not bad:
        for r in json.loads((root / "data" / "runs.json").read_text("utf-8")):
            bad += [f"runs.json 記錄的檔案不存在：{n}" for n in (r["xlsx"], r.get("csv_zip")) if n and not (root / "data" / n).exists()]
    page = root / "docs" / "index.html"
    for link in sorted(set(re.findall(r'(?:href|src)="([^"#?:$]+)"', page.read_text("utf-8")))):
        if not (page.parent / link).exists():
            bad.append(f"{page.name} 連到不存在的檔案：{link}")
    return bad


def content(funds):
    bad = [] if funds else ["網頁沒有任何基金"]
    for f in funds:
        lack = [k for k, v in (("名稱", f["name"]), ("資產類別", f["asset"])) if not v]
        if lack:
            bad.append(f"{f['id']} 缺少{'、'.join(lack)}")
    empty = [f["id"] for f in funds if not f["blocks"]]
    if len(empty) > config.MAX_DROP_PERCENT / 100 * len(funds):
        bad.append(f"{len(empty)}／{len(funds)} 檔沒有任何配置")
    return bad


def main():
    REPORT.unlink(missing_ok=True)
    bad = files()
    if not bad:
        try:
            funds = page_funds((ROOT / "docs" / "index.html").read_text("utf-8"))
        except (ValueError, IndexError, KeyError) as e:
            funds, bad = [], [f"網頁內嵌的資料無法解析：{e}"]
        else:
            bad = content(funds)
        scope = lambda t: json.loads(t)[0].get("classes", "A2 USD")  # noqa: E731
        old, runs = published("docs/index.html"), published("data/runs.json")
        if not bad and old and runs and scope(runs) == scope((ROOT / "data" / "runs.json").read_text("utf-8")):
            count = lambda fs: Counter(f["asset"] for f in fs)  # noqa: E731
            bad = compare(count(funds), count(page_funds(old)), config.MAX_DROP_PERCENT, os.environ.get("ACCEPT") == "true")
    if bad:
        REPORT.write_text("\n".join(bad[:30]) + "\n", "utf-8")
        print("\n".join("::error::" + x for x in bad[:30]))
        sys.exit("驗證沒有通過，不發布")
    print(f"驗證通過，可以發布（{len(funds)} 檔）")


if __name__ == "__main__":
    main()
