# AGENTS.md — juku-attendance 專案規則

給 AI 助手與開發者的專案規則。詳細內容見 [docs/PROJECT-HANDBOOK.md](docs/PROJECT-HANDBOOK.md)。

## 文件結構（只維護這幾份）

| 檔案 | 用途 |
| ------ | ------ |
| `README.md` | 專案入口、快速開始（英文） |
| `CHANGELOG.md` | 版本歷史（Keep a Changelog，最新在上） |
| `USER-UPDATES.md` | 用戶版更新公告（書面語、無技術細節，可直接貼 WhatsApp）。寫法見下面「用戶公告」 |
| `docs/PROJECT-HANDBOOK.md` | 唯一詳細文件：架構、各功能規則、部署、運維、已知缺口（§5）、資料庫設計與 ER 圖（§10） |
| `docs/DESIGN-GUIDE.md` | 設計提醒：下次加功能怎麼做、資料庫命名、模組怎麼組成 ERP。功能細節仍看手冊 |
| `docs/archive/` | 舊工作紀錄，只讀，不再更新 |
| `apps/*/README.md`、`deploy/README.md` | 只放該資料夾的常用指令，細節連去手冊 |

不要在 `docs/` 再新增其他文件。功能與運維寫進手冊；設計原則的教學提醒寫進 `docs/DESIGN-GUIDE.md`。

## 每次改動必須同步的文件

| 改了什麼 | 要更新 |
| ------ | ------ |
| 任何會 push 到 `main` 的功能／修正 | `CHANGELOG.md` 最上面加一筆（新增／變更／修正／部署） |
| 用戶看得到的變化（新功能、畫面、列印、操作流程） | `USER-UPDATES.md` 的「未部署」區，按「用戶公告」寫法加一筆；純內部改動（重構、文件、測試）不用寫 |
| 業務規則、API、頁面行為 | 手冊 §1 對應功能章節（§1.9 課程 … §1.14 Inventory） |
| 新增、搬移或改名手冊 §1.2 列出的檔案 | 同一份文件改動更新手冊 §1.2 對照表 |
| 新 API 端點或權限 | 手冊 §1.6 授權表 |
| 新環境變數 | 手冊 §1.7（及 §3.7 如影響部署）、`apps/api/.env.example` |
| 新 migration | 手冊 §6.4 與 §10.1 的 Alembic head、§10.2／§10.3 ER 圖欄位 |
| 發現但暫不修的問題 | 手冊 §5 加一條 `#M<n>`／`#L<n>`（位置／問題／建議） |
| 修好 §5 的問題 | 從 §5 移除，記入 CHANGELOG |

歷史紀錄（「YYYY-MM-DD 更新」）只寫進 CHANGELOG，不要疊在手冊裡。

## 用戶公告（`USER-UPDATES.md`）

- 給用戶一眼看懂。一句寫結果，下一句才寫限制或例外。不寫程式怎樣判斷，不寫欄位名稱。
- 用書面語。不用粵語口語，例如不用「嘅、唔、嚟、咗、係、嗰」。
- 畫面上看得到的名稱用英文，跟該品牌側欄和按鈕一致。CPA 例子：Invoice、Shift、Team、Client、Service、Generate、Draft、Issue。補習社例子：Invoice、Shift、Location、Student、Course、Generate。句子其餘部分仍用中文。
- 標題不要加【正式機】或【測試機】。檔頭的三條網址保留：CPA 是 `http://35.73.36.116`，CCTH 是 `http://18.177.165.166`，補習社是 `http://57.180.114.85`。
- 文件分兩區：`# 未部署` 在上，`# 已部署` 在下。新公告一律寫進「未部署」區，直接用 `###`，不加日期和 Ctrl+F5 那句。沒有待部署內容時，「未部署」區寫「目前沒有待部署的更新。」
- 三台伺服器部署成功後，只把這次上線版本包含的公告移到「已部署」區，日期用部署當天。
- 「已部署」區同一日只有一個 `## DD/MM/YYYY`。當天再有部署就加進這一段，不要再開一個同日期。
- `###` 只用側欄上的短名，例如「Invoices」「Shifts」「改登入密碼」。做法、限制、例外只寫在 `-` 條列。每個題下面放該頁網址，網址前面標 **CPA**、**CCTH** 或 **補習社**。CPA 和 CCTH 畫面用字相同。三邊都有就三條都標，例如 `**CPA** http://35.73.36.116/attendance/invoices`。
- 寫之前先對已有句子。新改動如果取代舊說法，改掉或刪掉舊句，只留最新的。舊句在「已部署」區時，先在「未部署」區用 `>` 提示記下日期、頁面和改法，部署後才改舊句並刪除提示。舊日期的公告不必整篇重寫。
- 改動會影響已經在用的畫面、列印或已儲存的資料時，回覆和公告都要列出影響：哪一頁少了或多了什麼、列印變成怎樣、舊資料還在不在。不要只寫新功能。改動越大，越要先講會動到哪裡。
- 「已部署」區每次公告在日期下面先寫一句：更新後請按 Ctrl+F5 強制重新整理一次，再繼續使用。頁面若仍是更新前的版本，儲存可能失敗。

## 檔案對照

改產品檔時，先讀手冊 [§1.2 全專案檔案對照](docs/PROJECT-HANDBOOK.md#12-全專案檔案對照)。畫面看畫面表；API、Web 共用、Mobile、部署看對應那張表。直接開列出的檔，不要先全庫搜路徑。對照表沒有這一列，或路徑不對，就在同一份文件改動裡補上。

## 部署要點

- 使用者說部署時，先讀 `.cursor/skills/deploy-attendance/SKILL.md` 再連線。不要只找 SSH config。
- **push 到 `main` 只會經 GitHub Actions 推 image。** 網站要在伺服器跑 `update.sh` 才會換版。
- CPA `Ubuntu-Aqua-Attendance-Demo`（`35.73.36.116`）先更新。CCTH `ccth-erp`（`18.177.165.166`）第二。補習社 `Ubuntu-Aqua-Attendance`（`57.180.114.85`）先 `./backup.sh` 再更新，放最後。三台都是 `~/aqua-attendance/deploy` 的手動複製，拉本 repo `:main`。CCTH 用 `C:\Users\Kendrick\Desktop\gold-key\ccth-erp-key.pem`，Lightsail 用原本那把 Lightsail 金鑰。
- `Ubuntu-testing-deploy` 已改拉 `aqua-erp-suite`，不要對它部署本 repo。
- 只給單一網站的功能用 runtime flag（見 `/api/features`、`useFeatureFlags`），不要用 build-time `VITE_*` 變數。

## 驗證指令

- API：`cd apps/api && python -m pytest -q`（全套約 15 分鐘；改動小時先跑相關測試檔）。
- Web：`cd apps/web && npm run typecheck`；改過的檔案跑 `npx eslint <files>`。
- Migration：`cd apps/api && python -m alembic upgrade head`（PATH 上通常沒有裸 `alembic`）。

## Git

- Conventional Commits：`<type>(<scope>): <subject>`，一個 commit 一個邏輯變更。
- 程式碼和文件分開 commit（例如 `feat(...)` 再 `docs: ...`）。
- 不要 commit `apps/api/uvicorn_inv.log`、`.env`、`test.db`。
