# Yuri-books-radar

台版 / 日版百合新刊抓取 + 展示网站：GitHub Actions 每 2 小时抓一次，把新书信息写进 data/books.json，网站直接读它。

## 网站

- 地址：https://blueseegrass.github.io/Yuri-books-radar/ （仓库 Settings → Pages → Source 需选 “GitHub Actions”，由 .github/workflows/deploy-site.yml 构建并部署）
- 书架：按「系列」成一个格子（封面、标题、日版中文译名、作者 · 出版社、共几本、状态）；点进一个系列看每一卷、每个版本（普通版 / 首刷限定版 / 首刷附錄版 / 特裝版 / 豪華版…）的出版日、价格、状态与来源链接
- 搜索：书名 / 作者 / 出版社 / 日版中文译名 / 版本名（空格分隔多关键词）；按 / 聚焦搜索框
- 筛选与排序：状态标签（预购中 / 已定档 / 已发售）、地区（台版/日版）、出版社、作者；出版日新→旧、即将发售优先、旧→新、书名
- 详情页带 hash 链接（#s=…），可直接分享；返回列表保留筛选与滚动位置
- 文件：index.html、assets/style.css、assets/app.js、assets/favicon.svg、.nojekyll
- 数据：data/books.json（含 price、cover、cover_file 字段）；data/title_zh.json（日版作品中文译名表）；data/overrides.json（显示规则，见下）；assets/covers/（脚本自动下载并压缩到 260px 宽的封面缓存）

## 显示规则（data/overrides.json）

- adult_titles / adult_keywords：完全 18+ 的作品 → 只在「18+ 限制级专区」出现（首页入口 → 18+ 确认弹层后可见）；正常列表、搜索、标签计数、统计都不显示也不计入。只是沾一点性描写的不列入
- exclude_keywords / exclude_titles：完全排除（性转百合、百破、边缘题材《鐵球與鎖鏈》及套书 等），不显示也不计入统计
- 匹配时忽略大小写、全半角与空格；系列标题或其中任一本书的标题命中即生效
- 数据更新后：radar.yml 提交 data/ 后会自动触发 deploy-site.yml 重新部署；直接改前端 / data 的 push 也会触发 deploy-site.yml

## 抓取

- 来源：東立 預定出書（百合姬系列）、金石堂 GL /百合 分类、一迅社 百合姫 官网新刊告知、楽天ブックス 百合姫コミックス 预约
- 每本书抓取：标题 / 卷 / 版本 / 作者 / 出版社 / 出版日 / 状态 / 价格 / 封面 / 来源链接；新书自动去重合并、记录状态与改期
- 封面：下载后压缩成 260px 宽 JPEG 缓存到 assets/covers/；金石堂封面下载失败时再带 Referer 重试一次，仍失败就留空（网站显示文字占位，下次运行自动重试；预购新刊封面未上传时就是这种情况），不再抓商品页候选图（避免误用全站促销图）
- 开关在 config.json；定时在 .github/workflows/radar.yml（每 2 小时一次，改 radar/** 或 config.json 也会跑）
- 本地跑：pip install -r requirements.txt && python -m radar run（需要能连上这些站）；python -m radar status 看统计
- 本地看网站：在仓库根目录 python3 -m http.server 8765，然后打开 http://127.0.0.1:8765/
