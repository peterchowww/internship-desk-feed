# Internship Desk • 職位更新

[瀏覽金融及區塊鏈實習](https://internship-desk-pc-2026.gabledseahorse1.chatgpt.site/)

只有管理員確認後，GitHub Actions 才會執行 Python，從僱主公開招聘系統讀取資料。網站保留原有收藏及已核實的職位說明。職位可能提早截止，請以僱主官網為準。

## 如何使用

- 打開 [Refresh internships](https://github.com/peterchowww/internship-desk-feed/actions/workflows/refresh.yml)，按 Run workflow，選 main，勾選「確認搜尋並更新公開網站職位」，再按 Run workflow。沒有定時或推送觸發。執行不需 GPT 或自行建立 API 金鑰。
- 在 GitHub Desktop 先按 Fetch origin，再按 Pull origin 取得雲端最新提交。用 History 查看每次的 jobs.json 變更。
- 在終端執行 `python3 -m unittest -v` 測試規則，再用 `python3 update.py` 產生資料。建議使用 Python 3.11 或以上。

jobs.json 是測試及上一次查詢的資料。只有確認執行後才會寫入 published.json，網站會在下次讀取時載入，快取可能需約 15 分鐘才更新。

## 收錄範圍

程式按 Greenhouse、Workday 和 J.P. Morgan 公開欄位中的職位名稱和地點篩選。僅涵蓋 update.py 列出的僱主及搜尋範圍，未涵蓋所有招聘網站。職能分類只供參考，請到官方頁面核實資格、實際工作內容及截止日期。

jobs.json 的 complete 代表成功完成查詢的來源。未核實紀錄會保留上次核實日期。全數無結果時，程式以錯誤結束並保留舊檔。僅在有明確截止日或完整 Greenhouse 清單連續兩個不同查詢日都未出現同一職位時才標示關閉。
