# Yuri-books-radar

台版 / 日版百合新刊抓取 + 展示网站：GitHub Actions 每 2 小时抓一次，把新书信息写进 data/books.json，网站直接读它。

## 网站

- 地址：https://blueseegrass.github.io/Yuri-books-radar/ （首次需要在仓库 Settings → Pages → Source 选 “Deploy from a branch”，Branch 选 main、目录选 / (root)，保存后等 1–2 分钟）
- 功能：按 地区 / 状态 / 出版社 / 作者 筛选；搜索书名、作者、出版社（空格分隔多关键词）；排序（出版日新→旧、旧→新、状态可买在前、书名）；按 / 聚焦搜索框
- 文件：index.html、assets/style.css、assets/app.js、assets/favicon.svg、.nojekyll
- 数据更新后（bot 提交 data/books.json）GitHub Pages 会自动重建，不用改 workflow

## 抓取

- 来源：東立 預定出書（百合姬系列）、金石堂 GL /百合 分类、一迅社 百合姫 官网新刊告知、楽天ブックス 百合姫コミックス 预约
- 数据：data/books.json —— 每本书的标题/卷/版本/作者/出版社/出版日/状态/来源链接
- 开关在 config.json；定时在 .github/workflows/radar.yml（每 2 小时一次，改 radar/** 或 config.json 也会跑）
- 本地跑：pip install -r requirements.txt && python -m radar run（需要能连上这些站）；python -m radar status 看统计
- 本地看网站：在仓库根目录 python3 -m http.server 8765，然后打开 http://127.0.0.1:8765/
