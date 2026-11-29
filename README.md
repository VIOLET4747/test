# 泓远智联 · 企业官网风格漏洞靶场

一个外观完整的工业企业官网。漏洞页面以独立模块存在，可以在站点控制台中分别控制“页面是否上线”和“漏洞是否开启”。后续新增漏洞页面只需要添加一个模块目录。

> 仅用于本地教学与授权测试。默认绑定 `127.0.0.1`，请勿部署到公网。

## 一键启动

环境要求：Python 3.9 及以上，无第三方依赖。

**直接双击 `一键启动靶场.bat`**（或 `start.bat`）即可：

1. 自动检测 Python 环境
2. 启动本地服务
3. 自动打开默认浏览器访问官网

如果服务已经在运行，再次双击不会重复启动，只会打开官网。

也可以使用命令行启动：

```powershell
# 启动并自动打开浏览器
python app.py --open

# 只启动服务，手动访问
python app.py
```

启动后访问：

- 官网：<http://127.0.0.1:8080>
- 站点控制台：<http://127.0.0.1:8080/admin>（仅本机可访问，需要登录）
- 题解与页面配置：<http://127.0.0.1:8080/admin/guide>（登录后可访问）

首次启动会自动创建 `data/site.db` 和 `data/modules.json`。如果 8080 端口已被占用，脚本会给出提示；可以设置其他端口：

```powershell
$env:PORT = "9000"
python app.py --open
```

关闭启动窗口或按 `Ctrl+C` 即可停止服务。

## 管理员登录

控制台和题解页面需要登录后才能访问，未登录时统一跳转到 `/admin/login`。

- 管理员账号：`admin`
- 密码：按交付时的要求设置，出于安全考虑不在 README 中保存明文
- 会话有效期：2 小时，可在控制台右上角退出登录
- 连续 8 次登录失败会锁定该 IP 10 分钟
- 密码使用 PBKDF2-SHA256 哈希保存在 `config/admin.json`，不会保存明文

如需修改密码，在项目目录执行：

```powershell
python tools/reset_admin_password.py
```

输入两次新密码后重启服务即可生效。

## 站点页面

| 页面 | 路径 |
| --- | --- |
| 首页 | `/` |
| 解决方案 | `/solutions` |
| 新闻中心 | `/news` |
| 新闻详情 | `/news/detail?id=1` |
| 站内搜索 | `/search?q=智能工厂` |
| 关于我们 | `/about` |
| 联系我们 | `/contact` |
| 隐私政策 | `/privacy` |
| 网站地图 | `/sitemap` |
| 站点控制台 | `/admin`（需登录） |
| 题解与配置 | `/admin/guide`（需登录） |

## 当前漏洞模块

| 模块 | 页面 | 路由 | 类型 | 默认页面 | 默认漏洞 |
| --- | --- | --- | --- | --- | --- |
| `news_detail` | 新闻详情 | `/news/detail` | SQL 注入 | 上线 | 开启 |
| `search` | 站内搜索 | `/search` | 反射型 XSS | 上线 | 开启 |

每个模块在 `/admin` 中都有两个独立开关，切换立即生效，无需重启：

- **页面访问**：关闭后该路由返回 404，相当于页面下线。
- **漏洞模式**：关闭后页面仍正常访问，但自动切换为安全实现。

### 1. SQL 注入：新闻详情

漏洞点：`modules/news_detail/handler.py` 在开启时将 `id` 参数直接拼接进 SQL；关闭后改用参数化查询。

```python
# 开启时
sql = "SELECT id, title, category, published_at, content FROM news WHERE id = %s" % news_id
row = conn.execute(sql).fetchone()

# 关闭时
sql = "SELECT id, title, category, published_at, content FROM news WHERE id = ?"
row = conn.execute(sql, (news_id,)).fetchone()
```

测试示例：

```text
正常访问： /news/detail?id=1
语法错误： /news/detail?id=1'
联合查询： /news/detail?id=-1 UNION SELECT 1,username,password_hash,email,'<p>leak</p>' FROM users
查看表结构： /news/detail?id=-1 UNION SELECT 1,name,sql,'2026-01-01','<p>x</p>' FROM sqlite_master
```

查询共有 5 列，分别显示为标题、分类、日期和正文。注入后第一条结果会直接渲染在页面上。语法错误时站点返回统一的 500 页面，详细 SQL 错误只输出在服务端控制台。

### 2. 反射型 XSS：站内搜索

漏洞点：`modules/search/handler.py` 在开启时将搜索关键词原样输出到结果页标题和结果统计中；关闭后关键词统一转义。

测试示例：

```text
/search?q=<img src=x onerror=alert(document.domain)>
/search?q=<script>alert('xss')</script>
```

为方便浏览器直接访问，也可以使用 URL 编码后的版本：

```text
/search?q=%3Cimg%20src%3Dx%20onerror%3Dalert(document.domain)%3E
```

### 开关行为

| 页面访问 | 漏洞模式 | 实际效果 |
| --- | --- | --- |
| 上线 | 开启 | 页面可访问，可触发 SQL 注入 / XSS |
| 上线 | 关闭 | 页面可访问，使用参数化查询 / 输出转义 |
| 下线 | 开启或关闭 | 路由返回 404，页面不可访问 |

站点控制台还会显示模块加载错误，并在添加新模块后提供「重新扫描模块」按钮。

## 新增一个漏洞页面

1. 复制 `modules/_template` 为新的目录，例如 `modules/careers`（目录名不要以 `_` 开头）。
2. 修改 `module.json` 中的 `id`、`name`、`route`、`vuln_type`、`vuln_short` 和 `description`。
3. 在 `handler.py` 中实现 `handle(query, enabled)`。
4. 在 `page.html` 中编写页面内容，可用 `sitecore.render_page()` 套用全站统一的页头页脚。
5. 打开 `/admin` 点击「重新扫描模块」，或重启服务。

`module.json` 字段：

```json
{
  "id": "careers",
  "name": "招聘职位",
  "route": "/careers/job",
  "vuln_type": "SQL 注入",
  "vuln_short": "SQLi",
  "description": "职位编号直接拼接进 SQL 查询，关闭后使用参数化查询。",
  "default_page_enabled": true,
  "default_enabled": true
}
```

`handler.py` 约定：

```python
def handle(query, enabled):
    # query: parse_qs 的结果，值为列表
    # enabled: 当前模块是否开启漏洞模式
    # 返回: (完整 HTML, HTTP 状态码)
    return html, 200
```

`sitecore.py` 提供 `get_db()`、`render_page()`、`news_card()`、`fmt_date()` 等公用方法。完整的可用骨架见 `modules/_template/`。

## 目录结构

```text
hongyuan-site/
├─ app.py                 # HTTP 服务、页面路由、模块加载与站点控制台
├─ sitecore.py            # 共享数据、SQLite、模板渲染与通用组件
├─ modules/
│  ├─ news_detail/        # SQL 注入模块
│  ├─ search/             # 反射型 XSS 模块
│  └─ _template/          # 新模块骨架（不会被加载）
├─ templates/             # 官网页面模板（含登录页与题解页）
├─ static/                # 样式、脚本、favicon
├─ config/
│  └─ admin.json          # 管理员密码哈希（不保存明文）
├─ tools/
│  └─ reset_admin_password.py
├─ data/                  # 自动生成：site.db / modules.json
├─ start.bat              # 启动脚本：启动服务并打开浏览器
├─ 一键启动靶场.bat        # 一键启动入口
└─ README.md
```

## 重置数据

停止服务后删除以下文件，再次启动即可恢复初始新闻与默认开关状态：

```text
data/site.db
data/modules.json
```

## 安全说明

- 服务默认只监听 `127.0.0.1`；改成 `0.0.0.0` 前请确认使用环境完全隔离。
- `/admin` 仅允许本机回环地址访问，并且需要管理员登录，不要暴露到公网。
- 这是故意包含漏洞的教学项目，请不要将代码用于真实业务系统。
- 页面中的企业、人物、客户、备案号和数据均为虚构，仅用于演示。
