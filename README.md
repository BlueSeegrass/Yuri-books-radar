# Yuri-books-radar

台版 / 日版百合新书监控：GitHub Actions 定时抓取 → 分级邮件通知（QQ 邮箱）。

## 百合新刊雷达 · 实现说明

仓库：BlueSeegrass/Yuri-books-radar（public）

免费版：GitHub Actions 每 2 小时抓一次台版/日版「百合」新书信息，按规则发到 QQ 邮箱。以后想做网站时，data/books.json 可以直接当数据源。

## 它盯什么（v0.1）

| 来源 | 覆盖 | 拿到什么 | 推送级别 |
|---|---|---|---|
| 東立 預定出書表 | 台版 · 東立 百合姬系列 | 书名/集数/作者/定价（没有出版日） | 每日摘要（预告） |
| 金石堂 GL /百合 分类（出版日期新到舊） | 台版 · 跨出版社 | 书名/卷/作者/出版社/出版日 | 出版日确认 → 即时；月底日期标暂定，进摘要 |
| 一迅社 コミック百合姫 官网「百合姫コミックスN月刊のお知らせ」 | 日版 · 一迅社 | 发售日/书名/卷/作者 | 已定档 → 即时（带日期） |
| 楽天ブックス「百合姫コミックス」予約受付中 | 日版 · 一迅社 | 发售日/ISBN/作者/预购状态 | 预购中 → 即时 |

说明：博客來目前对脚本请求返回 403（当前环境直连测试），所以台版用金石堂的 GL /百合 分类做跨出版社来源。其他出版社（角川、尖端、青文等）的百合书会通过金石堂 GL 分类出现；日版其他出版社（KADOKAWA、芳文社等）暂未覆盖，是下一轮要加的。

## 推送规则

- 即时邮件：命中关注（默认 tag=yuri，即所有百合）且状态变成「预购中」或「已定档且日期非暂定」，以及改期。
- 每日摘要：北京时间 21 点后第一次运行（cron 落在约 22:15）发出——只有预告/未定档的新书、变动、未来 14 天发售日历。没内容就不发。
- 暂定日期：台版日期如果落在月末（如 1/31），按「暂定」处理，不触发即时邮件；来源写了「頃」的也标暂定。

## 配置（config.json）

- watch.tags: ["yuri"] 表示所有百合都追；以后可以往 watch.authors / watch.series / watch.publishers 里加你想单独盯的作者、系列、出版社（点名追的一有动静就即时推）。
- digest_hour: 默认 21（北京时间）。
- sources.*.enabled: 单独关掉某个来源。

## 部署到 GitHub Actions

**自己从头搭（仓库主人）**

1. 在 GitHub 新建一个空仓库，名字 Yuri-books-radar。public / private 都可以：公开仓库的 Actions 分钟数不限（本项目现在就是 public），私有仓库每月有 2000 分钟免费额度。
2. 把本项目 push 上去（如果还没配 SSH key，见聊天里的说明）。
3. 仓库 Settings → Secrets and variables → Actions → New repository secret，逐个添加：
   - SMTP_HOST = smtp.qq.com
   - SMTP_PORT = 465
   - SMTP_USER = 你的QQ邮箱（xxx@qq.com）
   - SMTP_PASS = QQ邮箱 SMTP 授权码（QQ邮箱网页版：设置 → 账号 → 开启 POP3/SMTP 服务 → 生成授权码）
   - MAIL_TO = 你的QQ邮箱
   - MAIL_FROM = 你的QQ邮箱
4. 仓库 Actions 页签 → 启用 workflows → 选 yuri-books-radar → Run workflow：勾选 test_email 跑一次（会收到一封「初始化完成」摘要邮件，用来验证 SMTP 和整条链路）；想立刻看日报就勾 force_digest。
5. 之后每 2 小时自动跑一次，抓取结果会以 data/books.json 提交回仓库。

（本仓库已经做完第 1、2 步；作为仓库主人，只需要第 3–5 步。）

**别人想用：Fork 一份自己的，独立运行**

1. 打开 BlueSeegrass/Yuri-books-radar，点右上角 Fork 到自己的账号。
2. 在你自己 fork 出来的仓库里，按上面第 3 步添加 6 个 Secrets（填**你自己**的 QQ 邮箱和授权码）。
3. 打开 Actions 页签，点「I understand my workflows, go ahead and enable them」启用工作流。
4. 选 yuri-books-radar → Run workflow → 勾 test_email 跑一次验证。
5. 之后每 2 小时自动跑一次；关注范围（追哪些作者/系列/出版社）改你自己仓库里的 config.json。

不需要找仓库主（BlueSeegrass）要邮箱或授权码：Secrets 不会随 fork 复制，fork 是独立的一份，数据也提交在你自己的 fork 里。只想看数据、不想要邮件的话，直接浏览仓库里的 data/books.json 就行。

## 本地运行

    python3 -m venv .venv
    .venv/bin/pip install -r requirements.txt
    .venv/bin/python -m radar run --dry-run --force-digest   # 不发信，只写 outbox/ 预览并更新 data/books.json
    .venv/bin/python -m radar status

## 注意

- 个人自用、低频抓取：每源每 2 小时 1 次，金石堂最多翻 3 页。
- 页面改版时解析可能失效；单个来源失败不会影响其他来源，也不会把「抓取失败」当成「今天没新书」。
- 日期以来源页面为准；不提供自动下单。
