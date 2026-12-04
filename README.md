# 小豆邀请码 · 1小时新鲜码

小豆邀请码分享网站，唯一区别：**只罗列最近 1 小时内分享的邀请码**，过期自动消失。

上游原项目：<https://github.com/qiangsi/xiaodou-codes>，线上地址：<https://qiangsi.github.io/xiaodou-codes/>

本仓库为自建部署版本，地址：`https://<你的用户名>.github.io/xiaodou-codes/`

## 特性

- 🕐 时效 60 分钟：每条邀请码自带时间戳，倒计时结束自动从列表消失
- 🌐 多数据源自动抓取：V2EX、必应聚合（微博/小红书/贴吧/豆瓣/LINUX DO 的公开收录页，限定最近1小时）+ 贴吧/微博直连尽力尝试
- 🏷️ 每个码标注来源平台徽章 + 原帖链接，支持按来源筛选
- 📋 最新码大字块 + 全部新鲜码列表，点击即可复制
- 👍👎 能用 / 失效反馈（对爬虫码投票会自动并入网友码池），失效反馈多的码自动置灰
- ✍️ 分享可署名 X 账号，重复码自动判重
- 📡 双源合流：公共 MQTT 网友码池（EMQX → HiveMQ → Mosquitto 容灾）+ GitHub Actions 爬虫 feed
- 📱 移动端适配，单文件 `index.html`（内联 mqtt.js，双击本地打开也能用）

## 数据机制（双源合流）

**网友码池**：公共 MQTT retained topic `xdcodes/v1/pool`，任何人分享/反馈都会读改写并重发。

**爬虫 feed**：GitHub Actions 每 5 分钟跑 `crawler/crawl.py`（纯标准库），抓最近 1 小时内的公开帖，提取 6 位码后写入 `data/codes.json` 并提交，结果有变化才 commit。页面每 2 分钟拉一次 feed 与码池去重合并（码池条目优先，保留投票）。

feed 条目结构：

```json
{ "c": "AB12CD", "at": 1700000000000, "rv": 1700000000000, "src": "weibo", "su": "https://...", "who": "某人" }
```

- `src`：weibo / xhs / tieba / douban / v2ex / linuxdo / web / manual / share
- 只保留 `now - eff < 1h` 的码（`eff = min(at, rv)`，防本机时钟超前）
- **人工快照**：`crawler/manual.json` 补录需要登录才能抓到的渠道（微博正文、微信等），格式同上，`at` 可写帖子发布时间
- 测试通道：`?t=1` 走 `xdcodes-test/v1/pool`，`?feed=xxx.json` 可换 feed 源

**抓不到的渠道**：微博/小红书/抖音的搜索接口均有登录墙 + 反爬（实测 anonymous 全 403/432），只能靠必应收录页 + 人工快照兜底。

## 部署（GitHub Pages）

站点是纯静态文件，Pages 直接托管仓库内容即可，无需构建：

1. **开启 Pages**：仓库 → Settings → Pages → Source 选 `GitHub Actions`（推荐，部署走 `.github/workflows/pages.yml`），或选 `Deploy from a branch` 的 `main` / `root`。
2. **开启 Actions**：Actions 页签确认 `crawl-codes` 工作流已启用（默认 5 分钟跑一次爬虫，有变化才提交 `data/codes.json`）。
3. 首次部署完成后访问 `https://<你的用户名>.github.io/xiaodou-codes/`。

`crawl-codes` 提交 `data/codes.json` 后会触发 `deploy-pages` 重新发布，页面因此保持新鲜。

如果不想依赖 Actions 定时任务，也可以手动跑一次：

```
python3 crawler/crawl.py
```

## 本地运行

直接双击 `index.html`，或：

```
python -m http.server 8418
```

## 免责声明

独立社区项目，与字节无隶属关系。邀请码由社区成员分享，请自行甄别。
