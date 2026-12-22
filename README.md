# Yuri-books-radar

台版 / 日版百合新刊抓取：GitHub Actions 每 2 小时跑一次，把新书信息写进 data/books.json。

- 来源：東立 預定出書（百合姬系列）、金石堂 GL /百合 分类、一迅社 百合姫 官网新刊告知、楽天ブックス 百合姫コミックス 预约。
- 数据：data/books.json —— 每本书的标题/卷/作者/出版社/出版日/状态/来源链接。
- 开关在 config.json；定时在 .github/workflows/radar.yml。
- 本地跑：pip install -r requirements.txt && python -m radar run（需要能连上这些站）；python -m radar status 看统计。
