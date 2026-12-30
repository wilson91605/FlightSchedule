# FlightSchedule

[航班地球](https://wilson91605.github.io/FlightSchedule/) · [機場動態](https://wilson91605.github.io/FlightSchedule/airport.html) · [近期時刻表](https://wilson91605.github.io/FlightSchedule/schedule.html)

**本網站由 AI 全程生成。** 網站程式、介面、飛機圖示與模擬動畫由 AI 製作。航班資料、地理圖資及衛星影像由第三方提供。

這是用於觀察桃園與松山機場航班的非商業視覺化作品。實測座標可能延遲。缺少回報時會依班表與航程推估。地面動線、跑道與停機位均為模擬，請勿據此進行飛航、地面作業或安排行程。

## 自動更新

GitHub Actions 在 UTC 每小時第 02、07、12 分鐘起每五分鐘執行，亦可在 Actions 手動執行 **Update flights and publish Pages**。排程與 Pages 快取可能造成延遲。超過十分鐘會標記為歷史快照。公開儲存庫連續 60 天沒有活動時，GitHub 可能停用排程，請到 Actions 檢查並重新啟用。

工作流程使用 GitHub 託管的標準 Linux 執行器。先取得機場班表與定位，驗證兩份快照再發布。只上傳 _site 內列出的前端檔案，快取和歷史資料不會寫入 Git 紀錄。建置失敗時保留上次成功發布的網站。部署來源使用 GitHub Actions，預設分支為 main。複製本專案時請先調整工作流程的儲存庫名稱限制。

## 本機執行

需要 Python 3.8 以上及 curl。在 Windows 開啟 Start.cmd，或執行下列指令後開啟 http://127.0.0.1:8776/ 。首次啟動需等待資料產生。

```sh
python server.py
```

產生靜態網站可執行下列指令。

```sh
python build_pages.py
python -m http.server 8000 --bind 127.0.0.1 --directory _site
```

## 資料與圖資

- [桃園國際機場即時航班](https://data.gov.tw/dataset/177644) 與台北松山機場 [國內離站](https://data.gov.tw/dataset/37317)、[國內到站](https://data.gov.tw/dataset/37319)、[國際離站](https://data.gov.tw/dataset/37242)、[國際到站](https://data.gov.tw/dataset/37248)，依[政府資料開放授權條款](https://data.gov.tw/license)使用。
- [adsb.lol](https://www.adsb.lol/)、[OpenSky Network](https://opensky-network.org/)、[adsbdb](https://www.adsbdb.com/)、[OurAirports](https://ourairports.com/data/)。
- 跑滑道幾何 © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright)。OpenStreetMap 及 adsb.lol 資料依 [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/) 授權。路網座標已投影及整理為動畫路徑。
- [Esri World Imagery](https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer)，Esri、Maxar、Earthstar Geographics 及 GIS User Community。地球貼圖來源為 [webgl-earth](https://github.com/turban/webgl-earth)。

## 桃園備援模式

若桃園即時航班資料連線失敗，先沿用三十分鐘內的有效快取，再使用 tpe_schedule.json。備援資料取自 2026 年 12 月 29 至 31 日的機場表定時間及[定期航班](https://data.gov.tw/dataset/7869)的近期星期規律。日期以外的班次標示為週期推估，可能與實際航班不符。定位仍由雲端另行查詢，實測指座標有回報，不代表機場已確認航班狀態。即時來源恢復後優先採用即時資料。
