# Patriot Daily Alerts — 重构版

[patriotdailyalerts.com](https://patriotdailyalerts.com/) 的全新实现：把原来的 WordPress（MH Magazine 主题）站点重写为一个轻量的 **Flask + Postgres** 应用，代码托管在 **GitHub**，由 **Railway** 自动构建部署。

## 架构

```
GitHub (main 分支)  ──push──▶  Railway 自动构建 (Nixpacks)  ──▶  gunicorn + Flask
                                                                     │
                                          Railway Postgres  ◀────────┘  (DATABASE_URL 自动注入)
```

| 层 | 选型 | 说明 |
|---|---|---|
| Web | Flask 3 + Jinja2 | 服务端渲染，无前端构建步骤 |
| 数据 | SQLAlchemy 2 + Postgres（本地 SQLite） | 文章 / 分类 / 静态页 / 订阅者 / 留言 |
| 部署 | Railway Nixpacks + gunicorn | `railway.json` 定义启动命令与健康检查 |
| CI | GitHub Actions | ruff + pytest，每次 push / PR 自动跑 |
| 内容迁移 | `tools/import_wp.py` | 通过 WordPress REST API 一键导入全部 2,000+ 篇文章 |

## 功能

- **前台**：首页（头条 + Top stories + 最新网格 + Most read 侧栏）、突发新闻滚动条、分类页、全站搜索、文章页（阅读进度条、分享、相关文章、上一篇/下一篇）、静态页（About / Contact / Privacy / Terms / Report Spam）
- **URL 完全兼容旧站**：文章仍是 `/{slug}/`，分类仍是 `/category/{slug}/`，旧的 `/category/latest-news/` 301 到 `/latest/`，所以搜索引擎收录和外链不受影响
- **邮件订阅**：三处订阅入口（底部横幅、侧栏、文中）；蜜罐防机器人；退订页 `/remove-from-our-email-list/`；可选推送到 BigMailer
- **联系表单**：留言入库，后台可查看
- **邮件提醒**：有新评论或联系表单留言时发邮件给编辑，邮件里有一键 Approve / Spam 链接（签名令牌，无需登录）。Railway 变量：`NOTIFY_EMAIL`（收件人）加发信通道，二选一：`RESEND_API_KEY`（推荐，HTTPS 接口）或 `SMTP_HOST` / `SMTP_PORT` / `SMTP_USER` / `SMTP_PASSWORD`（如 Gmail 应用专用密码）。后台 Comments 页有 “Send test email” 按钮验证配置。
- **读者评论**：文章页底部评论区（只需填内容，姓名可选、留空显示 Anonymous，浏览器会记住姓名；评论者本人可立即看到自己待审核的评论），蜜罐防机器人、每人每小时限 5 条；默认进后台 Comments 页审核后显示（Railway 变量 `COMMENTS_AUTO_APPROVE=1` 可改为无链接即自动通过，`COMMENTS_ENABLED=0` 关闭评论）
- **SEO**：canonical、Open Graph、`NewsArticle` JSON-LD、`/feed/` RSS、`/sitemap.xml`、`/robots.txt`
- **后台 Newsroom** `/admin/`：密码登录、CSRF 保护、文章增删改（草稿 / 定时发布 / 置顶头条）、静态页编辑、订阅者导出 CSV、留言箱；正文 HTML 经 bleach 过滤
- 响应式布局、无障碍（跳转链接、aria、减少动画偏好）

## 本地运行

```bash
python3 -m venv venv && source venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env            # 按需修改 ADMIN_PASSWORD 等
FLASK_ENV=development ADMIN_PASSWORD=dev123 python src/main.py
```

打开 http://localhost:5000 。首次启动会自动建表，并用 `tools/seed_data.json`（旧站最新 40 篇文章 + 5 个静态页快照）填充数据库。

运行测试与检查：

```bash
ruff check src tools tests && pytest -q
```

## 部署到 Railway

1. 把本目录推到 GitHub 新仓库（例如 `patriot-daily-alerts`）。
2. Railway → **New Project → Deploy from GitHub repo**，选择该仓库。Railway 会读取 `railway.json` 自动用 Nixpacks 构建并以 gunicorn 启动。
3. 在同一个项目里 **Add → Database → PostgreSQL**。Railway 会自动把 `DATABASE_URL` 注入到 Web 服务。
4. 在 Web 服务的 **Variables** 里添加：

   | 变量 | 必填 | 说明 |
   |---|---|---|
   | `SECRET_KEY` | ✅ | 长随机串，用于会话签名 |
   | `ADMIN_PASSWORD` | ✅ | 后台登录密码 |
   | `SITE_URL` | ✅ | 如 `https://patriotdailyalerts.com`（用于 canonical / RSS / sitemap） |
   | `GA_MEASUREMENT_ID` | 可选 | Google Analytics 4 的 `G-XXXX` |
   | `BIGMAILER_API_KEY` / `BIGMAILER_BRAND_ID` / `BIGMAILER_LIST_ID` | 可选 | 填了就把新订阅者同步到 BigMailer |
   | `AUTO_SEED` | 可选 | 默认 `1`；库为空时自动灌入示例数据，正式导入后可设为 `0` |
   | `EVERFLOW_API_KEY` | 可选 | Everflow 合作方后台的 publisher API key；多个网络用逗号分隔（每个网络各发一个）。设了就在 `SCHEDULE_EVERFLOW`（默认 `05:00` 太平洋时间）每天对账 |
   | `EVERFLOW_TIMEZONE_ID` / `EVERFLOW_POSTBACK_KEY` | 可选 | 默认 `80`（America/Los_Angeles）/ 空时由 `SECRET_KEY` 派生，只在要换 postback 密钥时设置 |

5. **Settings → Networking** 生成域名，测试无误后绑定 `patriotdailyalerts.com` 自定义域名，并把 DNS 的 CNAME 指向 Railway。
6. 之后每次 `git push main`，GitHub Actions 跑测试，Railway 自动重新部署。

## 从旧 WordPress 站导入文章

**最简单的方式**：登录后台 → **Import** 页（`/admin/import`），填数量（默认最新 300 篇，0 = 全部）点 **Start import**。导入在 Railway 服务内部后台执行，页面自动刷新进度，不需要任何命令行或公网数据库地址。

也可以用命令行（约 5 分钟，可重复执行，按 WordPress ID 去重更新）：

```bash
# 本地（连接线上库）：
DATABASE_URL='postgresql://...railway...' python tools/import_wp.py

# 或在 Railway 的服务里执行一次性命令（Railway CLI）：
railway run python tools/import_wp.py
```

可加 `--max 300` 只导入最新 300 篇。导入完成后建议把 Railway 里的 `AUTO_SEED` 设为 `0`。

## 图片：切域名前先镜像到仓库

文章里的图片地址都是 `https://patriotdailyalerts.com/wp-content/uploads/...` 的绝对路径。域名指向新站后这些地址会打到新站，所以切域名前要把文件搬过来：

```bash
python tools/migrate_images.py --max 300   # 与导入的文章数保持一致；0 = 全部（约 750 MB，不建议放 git）
git add src/static/uploads && git commit -m "Mirror images from WordPress" && git push
```

脚本把图片按原来的 `yyyy/mm/文件名` 存到 `src/static/uploads/`，Flask 在 `/wp-content/uploads/<路径>` 原样提供（一年缓存）。数据库里的地址不用改，切域名后自动生效，搜索引擎收录的旧图片地址也不会失效。重复运行只补缺失的文件。

Railway 的文件系统是临时的，所以后台的封面图字段采用 URL 而非上传；新文章的图片放到 `src/static/uploads/` 一起提交，或使用外部图床。

## 内容自动化流水线

每天一批（太平洋时间 19:00，五篇；GitHub 定时不可靠，所以在其后几小时内每半小时重试一次，守卫步骤保证一天只写一批），由 GitHub Actions 的 `content.yml` 定时执行，**自动发布**（AI 编辑判定 reject 的稿子才留为草稿）：

1. `tools/radar.py` 读取 Newsmax、Gateway Pundit、Western Journal、National Review、Washington Examiner、Fox、Daily Wire、Breitbart、NY Post、Daily Caller、Federalist、Just the News 的 RSS（被屏蔽的走 Google News），外加人物关注列表；把同一事件聚成一簇，按“几家同时报道 + 新鲜度 + 是否涉及关注人物”打分，并对照站内最近 14 天的文章去重。
2. `tools/write_stories.py` 对每个选题：Claude 用联网搜索和网页抓取读 2 到 3 家报道和一手来源 → 写 500 到 800 词原创稿（保守派视角、正文只用短引语并注明出处）→ 第二次 Claude 调用当编辑，逐条核对事实、引语和法律风险 → 配图（公众人物用 Wikimedia 授权照片，否则用 xAI 生成的无人脸新闻图，存入 `src/static/uploads/` 随代码提交）→ `POST /api/publish` 进入后台草稿，编辑意见显示在文章编辑页右侧。
3. 只有 AI 编辑判定为 reject 的稿子会留在后台 “Drafts awaiting review” 里；其余直接上线。想改回人工审核，把工作流里的 `STATUS=published` 改成 `draft`。

**成本控制**：每次调用都会在运行日志里打印 token 用量和估算费用，运行结束给出总额。默认 `STORY_EFFORT=medium`；调研每篇最多 3 次搜索加 3 次抓取、每页 6k token 并启用提示缓存。默认写稿用 `claude-opus-5-5`（`STORY_MODEL`），调研和编辑用 `claude-sonnet-5-5`（`RESEARCH_MODEL` / `EDITOR_MODEL`，新闻邮件也读 `EDITOR_MODEL`）；都可在仓库 Variables 里覆盖。

GitHub 仓库需要配置 Secrets：`ANTHROPIC_API_KEY`、`XAI_API_KEY`、`PUBLISH_TOKEN`（与 Railway 变量 `PUBLISH_TOKEN` 相同的长随机串）。也可以在 Actions 页面手动触发 `Content pipeline`，指定篇数。文章署名默认 Joseph Sosa（旧站沿用的署名），要换的话在仓库 Settings → Variables 里加 `STORY_AUTHOR`。

本地试跑：

```bash
pip install -r requirements-content.txt
export ANTHROPIC_API_KEY=... XAI_API_KEY=... PUBLISH_TOKEN=... SITE_URL=https://patriotdailyalerts.com
python tools/radar.py --print          # 看选题
python tools/write_stories.py --dry-run   # 看会选哪几篇
python tools/write_stories.py --count 1   # 真写一篇进草稿
```

## 订阅落地页 `/join/` 与感谢页 `/welcome/`

给付费流量（Taboola / Outbrain / Facebook）和转发引流用的独立页面，不带站点导航，唯一出口就是订阅表单。

- **文案**在 `content/landing.json` 里改：主标题、副标题、按钮、信任数字、卖点列表、读者证言（`testimonials` 为空时该区块隐藏，请只填真实读者的话）。`readers` 填了才显示读者数。
- **标题变体**：`/join/?h=border`、`?h=economy`、`?h=trump`、`?h=media`，让广告标题和落地页首屏说同一件事；在 `variants` 里增删。
- **来源追踪**：页面把 URL 上的 `utm_*` 写进隐藏字段，订阅者的 `source` 存为 `landing:<utm_source>:<utm_campaign>`，后台 Subscribers 页顶部按来源统计近 30 天 / 有效 / 全部签约数，用渠道花费除一下就是单个订阅成本。转发链接统一带 `utm_source=referral`。
- **预览**：页面中间的手机框内嵌最新一期 `src/static/newsletters/*.html`，也就是读者会收到的真实邮件。
- **感谢页**：提示加联系人（`from_email` 填了会显示具体地址）、当天投票、短信 / 邮件 / Facebook / X / Truth Social / Telegram 分享、今日头条。页面 `noindex`。
- **转化事件**：表单提交触发 GA4 `newsletter_signup`，感谢页触发 `sign_up`；Taboola / Facebook 像素代码放进 `pixels_html`，只在这两个页面加载。

## 欢迎邮件（注册后立即发送）

新订阅者入库的同时收到一封欢迎信，由 `src/welcome_email.py` 生成、通过 `notify.py` 已有的 Resend / SMTP 通道发出，不经过 BigMailer。

为什么要立刻发：读者刚填完邮箱的这几分钟是打开率最高的时刻，而 Gmail 和 Yahoo 判断后续邮件进"主要"还是"推广"，很大程度取决于这次早期互动。等到第二天早上才发第一封冷邮件，等于放弃这个机会。

- **文案**在 `content/welcome_email.json`：主题、预览文字、正文段落、三步收件箱设置说明、结尾邀请回复的话。`"enabled": false` 可关闭发送。
- **版式刻意做得朴素**：一个小 logo 加纯文字，不用日报那套大图加 READ MORE 按钮的营销模板。文字为主的邮件进主收件箱的概率明显更高，也更像编辑写给读者的一封信。
- **全篇只有一个要求**：把邮件拖进主收件箱。后面的今日头条（取最新 3 篇）和当天投票是动态内容，用来换取一次点击——点击本身就是发给邮箱服务商的正面信号。链接都带 `utm_source=welcome`。
- **重复注册不会重发**：已在列表里的地址再次提交不发，退订后重新加入会发。
- **List-Unsubscribe 一键退订**：邮件头带签名令牌指向 `/remove-from-our-email-list/<token>/`。POST 是邮箱服务商的一键退订，立即生效；GET 只预填确认表单，因为链接扫描器会跟 GET，不能让它误退订真实读者。
- **后台**：Subscribers 页有 **Preview welcome email**（浏览器里直接看，不发信）和 **Send test**（发一封到 `NOTIFY_EMAIL`）。
- 感谢页 `/welcome/` 的文案会跟着发送状态变化：配好通道时提示读者立刻去收件箱找这封信，没配好时退回"明早收到第一封"的说法。

Railway 变量：`RESEND_API_KEY`（推荐）或 `SMTP_*`，加上 `MAIL_FROM=news@patriotdailyalerts.com` 让发件地址和日报完全一致——读者做一次"加入联系人"才能对两边都生效。没配通道时不发信，注册流程照常。

> 注意：如果之后在 BigMailer 里也配了加入列表的自动回复，两边会同时发，二选一。

## Everflow 转化与收入

- **链接格式**：网站上 Everflow 的 offer 链接写成 `?sub1=pda-web&sub2={offer}&sub3={page}&sub4={click}&sub5={segment}`，点击时依次填成 offer（`o5`）、文章或投票（`a12` / `p3`）、点击 ID（`c456`）、储蓄档位。邮件链接是 `sub1=pda`。其他网络用 `{subid}`，打包成一个值（`pda-o3-p0-c45-snone`），也能对回点击。
- **与 PDW 共用账户**：PDW 和 PDA 用同一个 Everflow affiliate 账户，报表里也有 PDW 的转化（`sub1=pdw…`）。这些记为 Other，不会对到 PDA 的点击（两站的点击 ID 会重复）。
- **Postback**：Everflow 的全局 postback 只有一个、指向 PDW；PDW 设 `EVERFLOW_FORWARD=pda=<PDA 后台的 postback URL>` 后，把 `sub1` 以 `pda` 开头的转化转发到 PDA 的 `/api/everflow/postback`，按 `sub4` 对回点击，记到对应 offer 和文章。完整 URL（带密钥）在后台 `/admin/offers/` 的 Everflow 部分。
- **每日对账**：设置了 `EVERFLOW_API_KEY` 后，站内调度每天 05:00（太平洋时间）拉最近 30 天的转化明细，补漏（包括转发失败的）并更新被拒的单。后台也可以点 **Reconcile now**，或调用 `POST /api/everflow/sync?days=30`（`PUBLISH_TOKEN`）。
- **后台**：`/admin/offers/` 每条 offer 显示转化数、收入和 EPC（收入 / 人类点击）；approved 与 pending 计入收入，rejected 等单独显示。

## 邮件 Newsletter

版式照搬 Middle America News 的早晚报：600px 单栏、logo 页头、深蓝的“edition + 日期”条、三条头条（大标题链接 + 全宽配图 + 红色 READ MORE 按钮）、Also Trending 标题列表、两个 SPONSORED banner 位（头条上方、Also Trending 上方，和 MAN 的广告位同位置）、灰色页脚（退订、隐私、邮政地址、免责声明）。

- `tools/build_newsletter.py`：从站点接口取已发布文章，最近 16 小时内的前三篇做头条，其余做 Also Trending；**邮件主题由 Sonnet 5 按 Middle America News 的公式另写**（8 到 13 词、一个大写词、点名人物、留一个悬念、必须忠于原文），预览文字 = “and 第二条的同款钩子”；网站标题不变；所有链接带 UTM。输出到 `dist/newsletters/<日期>-<am|pm>.html/.txt/.json`，并复制一份到 `src/static/newsletters/` 作为 “View online” 页面。
- `tools/push_newsletter.py`：推到 BigMailer 建草稿活动（`--ready` 直接标记可发送）。需要 `BIGMAILER_API_KEY`、`BIGMAILER_BRAND_ID`；不设 `BIGMAILER_LIST_ID` 就发给品牌下全部列表，设了（可逗号分隔多个）就只发那些。默认挂 “30/60/10 Added” segment（`BIGMAILER_SEGMENT_ID` 可改，`none` = 不挂）。`--send-at 06:10` 排到下一个纽约时间 6:10（太平洋时间 3:10） 并标记可发送；网站定时器触发的日报自动用 06:10，手动触发的仍是草稿。
- `.github/workflows/newsletter.yml`：每天太平洋时间 21:00 前后（文章批次两小时后，同样带重试；当天新文章不足 3 篇时会等待）自动构建、提交 View online 页面、以**草稿**推入 BigMailer，由你在 BigMailer 里手动发送；也可手动触发并选择 `ready=true`。
- 底部 **Today's Poll**：每期一个问题（Sonnet 5 根据当天头条生成，失败则用配置里的备选问题轮换），读者点选项即投票，跳到站内 `/poll/<id>/` 结果页看百分比；后台 Polls 页看每期结果。
- **SPONSORED banner**：`config.json` 的 `sponsors.banners` 是素材池（`image` 放 `src/static/img/sponsors/`，1200px 宽 JPG；`url` 是 tracking link）。每期取两张、每天往后轮一位，`group` 相同的相似素材不会同期出现，`active: false` 暂停某张，`enabled: false` 整体关闭。链接自动带 Everflow 的 `sub1=pda&sub2=期号&sub3=top|mid&sub4=素材名`（HasOffers 的链接在 `url` 里用 `aff_sub=pda&aff_sub2={campaign}…` 写法）；`url` 里自己写了 `{campaign}` `{slot}` `{banner}` 占位符时按你写的来。
- 文案、地址、投票开关和备选问题在 `content/newsletter/config.json` 里改。

## 目录结构

```
src/
  main.py            # 应用工厂、Jinja 过滤器、自动建表/灌数据
  config.py          # 环境变量 → 配置
  models.py          # Category / Post / Page / Subscriber / ContactMessage
  seed.py            # 首次启动的示例数据
  importer.py        # WordPress REST API 导入逻辑（后台按钮 + CLI 共用）
  utils.py           # slug、HTML 过滤、日期格式化
  routes/
    public.py        # 前台页面、RSS、sitemap、robots
    api.py           # 订阅 / 退订 / 联系表单 / 健康检查
    admin.py         # 后台 Newsroom
  templates/         # Jinja2 模板（partials/ 为公共片段，admin/ 为后台）
  static/            # site.css / admin.css / site.js / 图标
tools/
  import_wp.py       # 导入器的命令行入口
  migrate_images.py  # 把旧站图片镜像到 src/static/uploads/
  radar.py           # 选题雷达（RSS + Google News，聚类打分）
  write_stories.py   # Claude 写稿 + 编辑审核 + 配图 + 发布为草稿
  fetch_person_photo.py / make_story_art.py / imgfit.py  # 配图
  seed_data.json     # 旧站快照
tests/test_app.py    # 端到端冒烟测试
Procfile / railway.json / runtime.txt / requirements.txt
.github/workflows/ci.yml
```
