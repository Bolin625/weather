# 台灣天氣預報網站

Python 抓中央氣象署資料 → 產生網頁 → GitHub Actions 定時更新 → GitHub Pages 上線。

## 步驟
1. 到 https://opendata.cwa.gov.tw 註冊會員，取得 API 授權碼（CWA- 開頭）。
2. 在 GitHub 建立一個 Public repository，分支使用 main。
3. 上傳 build.py 和 README.md。
4. 按 Add file → Create new file，檔名輸入 `.github/workflows/deploy.yml`，貼上該檔內容。
   （`.github` 是隱藏資料夾，用拖曳上傳很容易漏掉。）
5. Settings → Secrets and variables → Actions → New repository secret
   名稱 `CWA_API_KEY`，值貼上授權碼。**不要把授權碼寫進程式。**
6. Settings → Pages → Source 選 **GitHub Actions**。
7. Actions → 更新天氣網站 → Run workflow。
8. 網址：`https://你的帳號.github.io/repository名稱/`

## 在自己電腦測試（建議 Python 3.12）
macOS / Linux：`CWA_API_KEY=你的授權碼 python3 build.py`
Windows PowerShell：`$env:CWA_API_KEY="你的授權碼"; python build.py`
完成後打開 `site/index.html`。

## 注意
- GitHub 排程可能延遲；公開 repository 超過 60 天沒有活動，排程會被停用，到 Actions 頁面重新啟用即可。
