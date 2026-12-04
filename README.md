# 小豆邀请码 · 1小时新鲜码

小豆邀请码分享网站，唯一区别：**只罗列最近 1 小时内分享的邀请码**，过期自动消失。

## 🔗 链接

| | 地址 |
| --- | --- |
| **线上站点** | https://xiexinyi525-debug.github.io/xiaodou-codes/ |
| **本仓库** | https://github.com/xiexinyi525-debug/xiaodou-codes |
| **上游原项目** | https://github.com/qiangsi/xiaodou-codes |

本仓库是上游项目的自建部署版本：站点逻辑与爬虫完全沿用原项目，部署地址换成自己的 GitHub Pages。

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

站点是纯静态文件，Pages 直接托管仓库内容即可，无需构建。

本仓库当前的 Pages 配置：

- **Source**：`Deploy from a branch` → `main` / `/ (root)`（build_type 为 `legacy`）
- **Actions**：`crawl-codes` 每 5 分钟跑一次爬虫；`pages.yml` 作为 `GitHub Actions` 模式的备选方案保留

刷新链路：`crawl-codes` 有变化时提交 `data/codes.json` → 触发 Pages 重新构建 → 线上站点拿到新数据。页面自身也会每 2 分钟拉一次 feed，所以即使构建有延迟也不会长时间显示旧数据。

**重新部署到自己的账号**：

```bash
# 1. 建仓并推送
gh repo create xiaodou-codes --public --source=. --remote=origin --push

# 2. 开启 Pages（Source 选 main / root）
gh api -X POST repos/<你的用户名>/xiaodou-codes/pages \
  -f "source[branch]=main" -f "source[path]=/"

# 3. 确认定时任务在跑
gh workflow list -R <你的用户名>/xiaodou-codes
```

> ⚠️ 推送 `.github/workflows/*.yml` 需要 token 带 `workflow` scope。默认的 `repo` 权限会被 GitHub 拒绝（`refusing to allow an OAuth App to create or update workflow`）。用 `gh auth refresh -h github.com -s workflow` 补一次授权即可。

手动跑一次爬虫：

```
python3 crawler/crawl.py
```

## 本地调试

**起个本地服务**（推荐，路径解析和线上完全一致）：

```
python3 -m http.server 8418
```

然后打开 <http://127.0.0.1:8418/>。也可以直接双击 `index.html`，但用 `file://` 打开时部分浏览器会拦截 `fetch`，feed 可能拉不到，调试时建议起服务。

**常用调试开关**：

| 需求 | 做法 |
| --- | --- |
| 校验码提取逻辑是否正常 | `python3 crawler/crawl.py --selftest`（跑内置用例，通过则打印 `selftest PASS`） |
| 只跑某一个抓取源 | `python3 crawler/crawl.py --only=v2ex`（多个源用逗号分隔：`--only=v2ex,bing`） |
| 换 feed 数据源 | `http://127.0.0.1:8418/?feed=xxx.json` |
| 走 MQTT 测试通道 | `http://127.0.0.1:8418/?t=1`（topic 变为 `xdcodes-test/v1/pool`，不会污染正式码池） |
| 补录需要登录才能看到的渠道 | 在 `crawler/manual.json` 里按 feed 条目格式写一条 |

> `--only=` 会直接覆写 `data/codes.json`，调试时若只想看结果不想改文件，改用 `python3 -c "import crawler.crawl as c; print(c.run(only=['v2ex'], quiet=True))"`。

**排查方向**：

- 页面显示「码池暂时空了」→ 先看抓取时间是否在更新（页面顶部有「全网抓取时间」）。若停在旧时间，说明 Actions 没跑或 feed 拉取失败，按 `?feed=` 换源定位。
- 右上角状态停在「正在连接 EMQX…」→ MQTT 未连通，页面会自动切到 HiveMQ → Mosquitto 容灾；全失败则只剩爬虫 feed 单源。
- 想复现线上看到的某条码 → 看 `data/codes.json` 里对应条目的 `src`（来源）和 `su`（原帖链接），点进去能直接核对是不是被误过滤。

**目录结构**：

```
index.html                    单文件前端（内联 mqtt.js）
crawler/crawl.py              抓取器，纯标准库
crawler/manual.json           人工补录快照（可选）
data/codes.json               抓取结果 feed
.github/workflows/crawl.yml   5 分钟定时抓取
.github/workflows/pages.yml   Pages 备选发布方案
```

## 免责声明

独立社区项目，与字节无隶属关系。邀请码由社区成员分享，请自行甄别。
