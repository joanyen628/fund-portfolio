---
name: verify
description: 修改爬蟲、設定、網頁或 workflow 之後、回報完成或開 PR 之前，用來驗證 fund-portfolio 沒有被改壞。
---

# 驗證 fund-portfolio

在專案根目錄依序執行，任何一步失敗就先修好再繼續。需要 Python 3.12 與 `pip install -r requirements.txt`。

## 1. 語法與規則測試（一定要跑，不連網）

```bash
python -m compileall -q main.py fetch.py parse.py report.py config.py alert.py tools scripts
```

```bash
python tools/test_gate.py
```

## 2. 重建網頁並驗證（一定要跑，不連網）

```bash
python tools/build_site.py data docs
```

```bash
python scripts/validate_data.py
```

會檢查 JSON 語法、必要欄位、網頁引用的檔案，以及總檔數不低於線上版本的 90%、沒有任何一個資產類別歸零。結束代碼不是 0 就是沒通過，原因在 `validate_report.txt`。

## 3. 小規模實抓（改了抓取或解析才需要）

只抓 3 檔，結果放在 `output/dry`，不會動到網站資料：

```bash
python main.py --test --force --out output/dry
```

確認 3 檔都成功，且配置、參考指標、前十大持股都有內容。不要對這份結果執行 `collect.py`。


被網站擋下就停，如實寫「實抓未完成」，不要加快、並行或換方式硬闖。

## 4. 看畫面（改了網頁才需要）

```bash
python -m http.server 8765 --directory docs
```

確認展開基金、切換類別、右上角選單都正常，手機寬度沒有橫向捲動。本機看不到線上人數是正常的，統計服務只接受正式網址。

## 5. 還原產生檔

```bash
git status --short
```

第 2 步會重寫產生檔，PR 不要帶進去。先看上面的清單，確認沒有自己要保留的 `data/` 修改，再還原：

```bash
git restore docs data
```

## 回報

列出每一步的結果、改前與改後的檔數。沒跑的步驟寫明「沒跑」與原因。
**不可以**為了通過而放寬門檻、跳過檢查或使用 ACCEPT。
