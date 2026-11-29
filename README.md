# 泓远智联 · 企业官网风格漏洞靶场

一个外观完整的工业企业官网，内部包含可开关的漏洞页面。项目使用 Python 标准库，无第三方依赖。

> 仅用于本地教学与授权测试。默认只监听 `127.0.0.1`，请勿部署到公网。

---

## 给 AI 维护者的速读

维护本项目前，请先阅读本节。详细说明在后面的章节。

### 必须保持的设计约束

1. **公开官网不能出现“靶场 / 漏洞 / SQL 注入 / XSS”等字样。**  
   漏洞只能藏在正常业务页面里，不能破坏官网的真实感。
2. **漏洞逻辑只能放在 `modules/<module_id>/handler.py`。**  
   不要在 `app.py`、`sitecore.py` 或公共模板里直接加入新的漏洞。
3. **每个模块必须同时具备“漏洞实现”和“安全实现”。**  
   控制台关闭「漏洞模式」后，页面仍要正常工作，并且不能被利用。
4. **控制台和题解页必须保持登录保护，并只允许本机访问。**  
   不要移除 `/admin` 的认证、会话、限流或回环地址检查。
5. **新增或修改漏洞后，必须同步更新题解页 `templates/guide.html` 和本 README。**
6. **不要提交运行时文件**：`data/site.db`、`data/modules.json`、`__pycache__`、浏览器截图等。
7. **不要在仓库里写明文密码或 Token。** 管理员密码只以 PBKDF2 哈希保存在 `config/admin.json`。

### 常用文件

| 文件 | 作用 |
| --- | --- |
| `app.py` | HTTP 服务、核心页面、管理员认证、模块加载、后台路由 |
| `sitecore.py` | SQLite 初始化、新闻数据、通用模板渲染、卡片组件 |
| `modules/<id>/handler.py` | 某个漏洞页面的业务逻辑与漏洞/安全双实现 |
| `modules/<id>/page.html` | 某个漏洞页面的内容模板 |
| `modules/<id>/module.json` | 某模块的 id、名称、路由、漏洞类型、默认状态 |
| `templates/admin_login.html` | 管理员登录页 |
| `templates/admin.html` | 控制台首页 |
| `templates/guide.html` | 题解与配置页面 |
| `static/site.css` | 官网样式 |
| `static/admin.css` | 控制台、登录页、题解页样式 |
| `config/admin.json` | 管理员密码哈希（不保存明文） |
| `data/modules.json` | 自动生成，保存每个模块的 page/vuln 开关状态 |
| `data/site.db` | 自动生成，包含新闻、用户表 |

### 修改后的最低验证

```powershell
# 1. 语法检查
python -m compileall -q app.py sitecore.py modules tools

# 2. 启动
python app.py --open

# 3. 检查
#    首页 200
#    未登录访问 /admin -> 跳转 /admin/login
#    登录后 /admin 与 /admin/guide 可访问
#    漏洞页可触发
#    关闭漏洞模式后同页面变为安全实现
#    关闭页面访问后同路由返回 404
#    恢复开关
```

更完整的检查清单见[开发与验证](#开发与验证)。

---

## 快速启动

环境要求：Python 3.9 及以上，无第三方依赖。

直接双击 `一键启动靶场.bat`（或 `start.bat`），脚本会：

1. 检测 `py` / `python`
2. 启动本地服务
3. 自动打开默认浏览器

也可以手动启动：

```powershell
# 启动并打开浏览器
python app.py --open

# 只启动服务
python app.py
```

默认地址：

- 官网：<http://127.0.0.1:8080>
- 控制台：<http://127.0.0.1:8080/admin>
- 题解与配置：<http://127.0.0.1:8080/admin/guide>

更换端口：

```powershell
$env:PORT = "9000"
python app.py --open
```

关闭窗口或按 `Ctrl+C` 停止服务。重复启动时会自动识别已有实例，不会开启第二个进程。

---

## 管理员登录

控制台和题解页必须先登录。未登录访问 `/admin` 或 `/admin/guide` 会跳转到 `/admin/login`。

- 管理员账号：`admin`
- 密码：由项目所有者保管，不在仓库中保存明文
- 密码存储：PBKDF2-SHA256 + 随机盐，写入 `config/admin.json`
- 会话：随机会话 Token，`HttpOnly` + `SameSite=Strict` Cookie，有效期 2 小时
- 退出：控制台右上角「退出」
- 限流：连续 8 次密码错误，当前 IP 锁定 10 分钟

需要重置密码时，在项目目录执行：

```powershell
python tools/reset_admin_password.py
```

输入两次新密码后，重启服务生效。**不要**为了测试直接修改所有者正在使用的密码；建议把项目复制到临时目录后再重置。

---

## 当前模块与题解摘要

| 模块 | 页面 | 路由 | 类型 | 默认页面 | 默认漏洞 |
| --- | --- | --- | --- | --- | --- |
| `news_detail` | 新闻详情 | `/news/detail` | SQL 注入 | 上线 | 开启 |
| `search` | 站内搜索 | `/search` | 反射型 XSS | 上线 | 开启 |

每个模块在控制台有两个独立开关：

| 页面访问 | 漏洞模式 | 效果 |
| --- | --- | --- |
| 上线 | 开启 | 页面可访问，可触发漏洞 |
| 上线 | 关闭 | 页面正常，但使用安全实现 |
| 下线 | 任意 | 路由返回 404 |

完整题解、分步说明和可复制 Payload 在：

**控制台 → 题解与配置**，或 <http://127.0.0.1:8080/admin/guide>

### SQL 注入摘要

入口：`/news/detail?id=1`

```text
/news/detail?id=1'
/news/detail?id=-1 UNION SELECT 1,username,password_hash,email,'<p>leak</p>' FROM users
/news/detail?id=-1 UNION SELECT 1,name,sql,'2026-01-01','<p>schema</p>' FROM sqlite_master WHERE type='table'
```

查询共 5 列，页面将第 2、3、4 列分别渲染为标题、分类、日期。语法错误时返回统一 500 页面，详细 SQL 错误输出到服务端控制台。

对应代码：`modules/news_detail/handler.py`。

### 反射型 XSS 摘要

入口：`/search?q=...`

```text
/search?q=<img src=x onerror=alert(document.domain)>
/search?q=%3Cimg%20src%3Dx%20onerror%3Dalert(document.domain)%3E
```

关键词在漏洞模式下原样进入结果页标题与统计区域；关闭漏洞模式后统一转义。

对应代码：`modules/search/handler.py`。

---

## 运行架构

```text
GET /news/detail?id=1
  └─ SiteHandler._handle()
       ├─ 静态资源 / 后台 / 核心页面路由
       └─ ModuleManager.match("/news/detail")
            ├─ 页面开关关闭 → 404
            └─ SiteModule.handle(query)
                 └─ handler.handle(query, vuln_enabled)
                      ├─ enabled=true  → 漏洞实现
                      ├─ enabled=false → 安全实现
                      └─ render_page(...) → HTTP 响应
```

后台认证流程：

```text
本地回环检查
  └─ /admin/login（无需登录）
  └─ 其他 /admin/*（需要有效会话）
       ├─ 校验 Cookie 中的随机 Token
       ├─ 未登录 → 302/303 /admin/login
       └─ 已登录 → 控制台 / 题解 / 开关接口
```

模块扫描发生在服务启动和点击「重新扫描模块」时。模块开关状态保存在 `data/modules.json`。

---

## 目录结构

```text
hongyuan-site/
├─ app.py                       # 服务、核心路由、认证、模块管理、后台
├─ sitecore.py                  # SQLite、种子数据、模板渲染、通用组件
├─ modules/
│  ├─ news_detail/
│  │  ├─ module.json            # SQL 注入模块描述
│  │  ├─ handler.py             # 漏洞/安全实现
│  │  └─ page.html              # 新闻详情页面
│  ├─ search/
│  │  ├─ module.json            # 反射型 XSS 模块描述
│  │  ├─ handler.py
│  │  └─ page.html
│  └─ _template/                # 新模块骨架（不会被加载）
├─ templates/
│  ├─ base.html                 # 全站公共页头页脚
│  ├─ home.html / news.html / solutions.html / ...
│  ├─ admin.html                # 控制台首页
│  ├─ admin_login.html          # 登录页
│  └─ guide.html                # 题解与配置页
├─ static/
│  ├─ site.css / site.js        # 官网样式与交互
│  ├─ admin.css                 # 控制台/登录/题解样式
│  └─ favicon.svg
├─ config/
│  └─ admin.json                # 管理员密码哈希
├─ tools/
│  └─ reset_admin_password.py
├─ data/                        # 运行时自动生成
│  ├─ site.db
│  └─ modules.json
├─ start.bat / 一键启动靶场.bat
└─ README.md
```

---

## 模块系统

### 模块目录约定

```text
modules/<module_id>/
├─ module.json   # 必须
├─ handler.py    # 必须，提供 handle(query, enabled)
└─ page.html     # 推荐，页面内容模板
```

`ModuleManager` 会扫描 `modules/*/module.json`。

- 目录名以 `_` 或 `.` 开头会被跳过，因此 `_template` 不会被加载。
- `id` 必须唯一，`route` 必须唯一且以 `/` 开头。
- 模块加载失败不会影响整个站点，错误会在控制台显示。
- 删除模块目录后点击「重新扫描模块」，模块会从控制台消失。

### module.json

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

| 字段 | 必填 | 说明 |
| --- | --- | --- |
| `id` | 是 | 模块唯一标识，也是状态存储的 key；改名会丢失原有状态 |
| `name` | 是 | 控制台显示名称 |
| `route` | 是 | 访问路径，如 `/careers/job` |
| `vuln_type` | 否 | 漏洞类型展示文字，如“SQL 注入” |
| `vuln_short` | 否 | 控制台徽标，如 `SQLi` / `XSS` |
| `description` | 否 | 控制台中的说明；关闭漏洞时应描述安全实现 |
| `default_page_enabled` | 否 | 首次生成状态时页面是否上线，默认 `true` |
| `default_enabled` | 否 | 首次生成状态时漏洞是否开启，默认 `true` |

状态保存在 `data/modules.json`，结构如下：

```json
{
  "news_detail": { "page": true, "vuln": true },
  "search": { "page": true, "vuln": true }
}
```

### handler.py 契约

```python
def handle(query, enabled):
    # query: urllib.parse.parse_qs 的结果，格式为 {name: [value, ...]}
    # enabled: True = 漏洞模式；False = 安全模式
    # 返回: (完整 HTML 字符串, HTTP 状态码)
    return page_html, 200
```

约定：

- 返回 `None` 表示 404。
- 必须自行对来自数据库/用户的可信边界数据做转义（除非该位置就是故意留的漏洞）。
- 页面模板使用 `sitecore.render_page()` 渲染，它会套上公共页头页脚。
- 共享方法：`get_db()`、`render_page()`、`fmt_date()`、`news_card()`、`featured_news_card()`、`search_result()`、`page_error()`。
- `render_page` 是简单的 `{{key}}` 字符串替换，不是 Jinja：不会自动转义，也不会执行循环/条件。需要在 Python 中拼好 HTML 片段再传入。

### 页面模板

```python
from pathlib import Path
from sitecore import render_page

PAGE = Path(__file__).with_name("page.html")

def handle(query, enabled):
    # ...
    return render_page(
        PAGE,
        title="页面标题",
        description="页面描述",
        active="news",          # home/solutions/news/about/contact 或空字符串
        body_class="page-xxx",
        placeholder="value",
    ), 200
```

`page.html` 中可以使用 `{{placeholder}}`。公共页头、页脚、导航由 `templates/base.html` 自动套用。

### 新增后的加载方式

1. 在控制台点击「重新扫描模块」。
2. 或重启服务。
3. 新模块会出现在 `/admin`，并带有页面/漏洞两个开关。

修改已有模块的 `handler.py`、`page.html` 后，点击「重新扫描模块」通常即可生效。  
修改 `app.py`、`sitecore.py` 或管理员认证相关代码后，需要重启服务。

---

## 新增一个漏洞页面

下面以“服务网点查询”页面为例，做一个反射型 XSS。这个例子只演示流程，不要求真正加入项目；维护时可以参考它。

### 第 1 步：创建模块目录

```text
modules/service_center/
├─ module.json
├─ handler.py
└─ page.html
```

不要以 `_` 开头，否则不会被加载。

### 第 2 步：编写 module.json

```json
{
  "id": "service_center",
  "name": "服务网点查询",
  "route": "/service/center",
  "vuln_type": "反射型 XSS",
  "vuln_short": "XSS",
  "description": "网点关键词未经转义直接输出；关闭后使用 HTML 转义。",
  "default_page_enabled": true,
  "default_enabled": true
}
```

### 第 3 步：编写 handler.py

```python
# -*- coding: utf-8 -*-
"""服务网点查询：反射型 XSS 示例模块。"""

import html
from pathlib import Path

from sitecore import render_page

PAGE = Path(__file__).with_name("page.html")


def handle(query, enabled):
    keyword = query.get("keyword", [""])[0][:100]

    # 漏洞模式直接输出；安全模式转义。
    keyword_text = keyword if enabled else html.escape(keyword)

    # 放进 HTML 属性时始终转义，避免破坏表单结构。
    keyword_value = html.escape(keyword, quote=True)

    page = render_page(
        PAGE,
        title="服务网点查询",
        description="查询泓远智联服务网点。",
        active="contact",
        body_class="page-service",
        keyword_text=keyword_text,
        keyword_value=keyword_value,
    )
    return page, 200
```

### 第 4 步：编写 page.html

```html
<section class="page-hero page-hero-paper page-hero-narrow">
  <div class="container">
    <nav class="breadcrumb" aria-label="面包屑">
      <a href="/">首页</a><span>/</span><span>服务网点</span>
    </nav>
    <p class="section-kicker">SERVICE NETWORK</p>
    <h1>服务网点查询</h1>
  </div>
</section>

<section class="section">
  <div class="container">
    <form class="search-page-form" action="/service/center" method="get">
      <input type="search" name="keyword" value="{{keyword_value}}" placeholder="城市或区域">
      <button class="btn btn-dark" type="submit">查询</button>
    </form>
    <p class="search-summary">您查询的关键词：<strong>{{keyword_text}}</strong></p>
  </div>
</section>
```

### 第 5 步：加入官网入口

新模块不会自动出现在导航中。至少选择一处加入正常业务入口：

- `templates/base.html` 的导航或页脚
- `templates/contact.html` 的联系方式区域
- 某个业务页面的 CTA

例如在 `templates/contact.html` 的办公网点区域增加一个链接即可。  
如果只是想通过控制台测试，可以暂时不加公开入口，控制台的「打开页面」可以直接访问。

### 第 6 步：重新扫描并测试

1. 重启服务，或登录 `/admin` 点击「重新扫描模块」。
2. 页面应出现在控制台，且“页面上线、漏洞开启”。
3. 访问 `/service/center?keyword=test`，确认正常。
4. 使用 XSS Payload 测试，确认弹窗。
5. 关闭漏洞模式，再测试同一 Payload，确认被转义。
6. 关闭页面访问，确认路由返回 404。
7. 恢复两个开关。
8. 补充题解页与 README。

### 第 7 步：将入口和题解纳入文档

每个新漏洞至少需要更新：

- 本 README 的「当前模块与题解摘要」表格
- `templates/guide.html` 中的题解章节和目录
- 管理员控制台中的模块描述（`module.json` 的 `description`）

---

## 维护题解页（guide.html）

题解页是：

```text
templates/guide.html
```

访问地址：`/admin/guide`，必须登录，且只允许本机访问。

它由 `app.py` 的 `page_guide()` 直接读取文件返回，没有模板引擎、数据库或额外路由。修改 HTML 后刷新页面即可生效；如果浏览器缓存了 CSS，需要强制刷新。

### 增加一道题的题解

1. 在顶部的 `.guide-toc` 目录中增加锚点链接：

```html
<a href="#service-center">06 服务网点 XSS</a>
```

2. 在 `#faq` 之前增加一个 section：

```html
<section class="admin-panel guide-section" id="service-center">
  <div class="guide-section-head">
    <span>06</span>
    <div>
      <h2>服务网点查询：反射型 XSS</h2>
      <p>入口：<code>/service/center?keyword=...</code></p>
    </div>
  </div>

  <h3>第 1 步：确认反射点</h3>
  <p>搜索普通关键词，确认关键词出现在结果中。</p>

  <div class="guide-code">
    <div class="guide-code-head">
      <span>Payload</span>
      <button class="guide-copy" type="button">复制</button>
    </div>
    <pre><code>/service/center?keyword=&lt;img src=x onerror=alert(document.domain)&gt;</code></pre>
  </div>

  <h3>第 2 步：验证修复</h3>
  <p>在控制台关闭漏洞模式，确认页面正常但 Payload 被转义。</p>
</section>
```

3. 使用现有样式类：

| 类名 | 用途 |
| --- | --- |
| `.guide-section` | 题解卡片 |
| `.guide-section-head` | 编号 + 标题 + 入口 |
| `.guide-code` | 代码块容器 |
| `.guide-code-head` | 代码块顶部标签与复制按钮 |
| `.guide-copy` | 自动绑定复制逻辑的按钮 |
| `.guide-callout` | 普通提示 |
| `.guide-callout.is-warn` | 警告提示 |
| `.guide-steps` | 编号步骤列表 |
| `.guide-list` | 普通要点列表 |

4. 在 HTML 代码块中显示 Payload 时，必须转义 `<` 和 `>` 为 `&lt;` / `&gt;`，否则会破坏页面结构。
5. 复制按钮会自动复制最近的 `.guide-code` 中的 `<code>` 文本，不需要额外 JS。
6. 更新 README 中的模块摘要和测试命令。
7. 登录后实际点开题解页检查移动端显示。

### 题解写作建议

好的题解应包含：

- 入口 URL 和正常访问方式
- 漏洞点位于哪个模块、哪个参数
- 从“确认入口”到“完成利用”的步骤
- 可复制的 Payload
- 如何验证安全实现
- 可能遇到的 URL 编码/缓存问题
- 对应代码文件名

不要把题解写进公开官网页面。题解只放在登录后的 `/admin/guide` 和 README 中。

---

## 修改现有漏洞

以 `modules/news_detail/handler.py` 为例：

```python
if enabled:
    # 漏洞实现：不要参数化
    sql = "SELECT ... WHERE id = %s" % news_id
    row = conn.execute(sql).fetchone()
else:
    # 安全实现：参数化
    sql = "SELECT ... WHERE id = ?"
    row = conn.execute(sql, (news_id,)).fetchone()
```

修改时必须同时检查：

- 漏洞模式是否仍可触发
- 安全模式是否仍可正常访问、且不可触发
- 页面关闭时是否 404
- 正常新闻访问是否不受影响
- 题解中的列数、参数名、Payload 是否仍然准确
- 控制台模块描述是否仍然准确

`modules/search/handler.py` 同理：`display_q = q if enabled else html.escape(q)`。

---

## 数据与重置

数据库初始化在 `sitecore.py`：

- `SCHEMA`：`news`、`users` 表
- `NEWS_DATA`：种子新闻
- `USERS_DATA`：SQL 注入演示用的用户数据
- `init_db()`：首次启动时建库并插入种子数据

重置全部运行时数据：

```text
停止服务
删除 data/site.db
删除 data/modules.json
重新启动
```

这会恢复初始新闻、用户和模块默认开关状态。`config/admin.json` 不受影响。

---

## 开发与验证

### 语法检查

```powershell
python -m compileall -q app.py sitecore.py modules tools
```

### 启动与登录

```powershell
python app.py --open
```

- 未登录访问 `/admin`：应跳转到 `/admin/login`
- 登录页不应出现任何模块名或题解内容
- 错误密码：提示错误，不创建会话
- 正确密码：进入 `/admin`
- `/admin/guide`：登录后可访问
- 退出后再访问 `/admin`：重新要求登录

### 模块检查

对每个模块至少验证四种状态：

1. 页面上线 + 漏洞开启：可正常访问并触发漏洞
2. 页面上线 + 漏洞关闭：页面正常但漏洞失效
3. 页面下线 + 漏洞开启：404
4. 页面下线 + 漏洞关闭：404

### 官网回归检查

- `/`
- `/solutions`
- `/news`
- `/news/detail?id=1`
- `/search?q=智能工厂`
- `/about`
- `/contact`
- `/privacy`
- `/sitemap`

公开页面不应出现控制台、题解、漏洞类型等入口或字样。

### 移动端

至少检查 390px 宽度下的：

- 官网首页
- 控制台
- 登录页
- 题解页
- 新模块页面

### 静态资源缓存

CSS/JS 由服务返回，默认 `Cache-Control: public, max-age=3600`。修改样式后浏览器可能仍使用旧缓存，测试时强制刷新。

---

## 常见坑

| 问题 | 原因/处理 |
| --- | --- |
| 新模块没出现在控制台 | 检查目录名是否以 `_` 开头、`module.json` 是否合法、是否点了「重新扫描模块」 |
| 模块加载失败 | 看控制台的错误提示；常见原因是路由重复、缺少 `handler.py`、`handle` 函数签名不对 |
| 新页面返回 404 | 检查 `page` 开关；或 `module.json` 的 `route` 与访问路径不一致 |
| 关闭漏洞后页面 500 | 安全实现仍使用了无效的注入逻辑，或安全分支未处理空值 |
| 修改 CSS 不生效 | 浏览器缓存；强制刷新 |
| 修改 Python 不生效 | 重新扫描或重启服务；`app.py`/`sitecore.py` 必须重启 |
| 题解页 404/跳登录 | 题解页需要登录；未登录会跳 `/admin/login` |
| 题解 Payload 显示成 HTML | 代码块中的 `<` `>` 没有写成 `&lt;` `&gt;` |
| 登录不上去 | 检查 `config/admin.json` 是否存在且格式正确；必要时重置密码并重启 |
| 第二次启动失败 | 已有实例在运行；再次双击启动脚本会打开官网而不是重复启动 |
| 页面中文乱码 | 所有文件保持 UTF-8；Windows 批处理已设置 UTF-8 |

---

## Git 工作流

当前仓库：

```text
https://github.com/VIOLET4747/test.git
分支：main
远程名：origin
```

修改后：

```powershell
git status
git add -A
git commit -m "feat: add xxx vulnerability page"
git push
```

提交前确认：

- 没有 `data/site.db`、`data/modules.json`
- 没有 `__pycache__`
- 没有明文密码、Token、真实客户数据
- 题解和 README 已更新
- 两个开关状态已测试并恢复

`config/admin.json` 会随仓库提交，因为它只包含密码哈希，且克隆后需要它才能登录。**不要**在仓库任何文件中写入明文密码。

---

## 给其他 AI 的任务模板

可以把下面这段直接交给维护用 AI：

```text
先完整阅读 README.md 和 templates/guide.html，理解模块系统、管理员认证和
“页面访问 / 漏洞模式”两个开关的语义。

任务：新增一个漏洞页面。
- 路由：/your/path
- 漏洞类型：...
- 漏洞实现：...
- 安全实现：...
- 参考 modules/_template/ 和已有模块的代码风格
- 不要修改公开官网的视觉风格，不要暴露“靶场/漏洞”字样
- 同步更新 templates/guide.html 和 README.md
- 运行 python -m compileall -q app.py sitecore.py modules tools
- 验证页面上线/下线、漏洞开启/关闭四种状态
- 不要提交 data/site.db 或 data/modules.json

完成后说明修改了哪些文件、如何访问、如何验证。
```

---

## 安全声明

- 本项目故意包含 SQL 注入与 XSS，仅用于本地教学和授权测试。
- 服务默认绑定 `127.0.0.1`；管理后台还有登录和回环地址限制。
- 不要把本项目部署到公网，不要用于真实业务系统。
- 页面中的企业、人物、客户、备案号和数据均为虚构。
- 仓库中的管理员配置只保存密码哈希；请使用强密码，并避免复用其他服务的密码。
