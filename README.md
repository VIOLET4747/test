# 泓远智联 · 企业官网风格漏洞靶场

一个外观完整的工业企业官网，包含客户服务中心与可开关的漏洞页面。平台鉴权使用 JWT，并故意留下弱密钥越权漏洞。项目使用 Python 标准库，无第三方依赖。

> 仅用于本地教学与授权测试。默认只监听 `127.0.0.1`，请勿部署到公网。

---

## 给 AI 维护者的速读

维护本项目前，请先阅读本节。详细说明在后面的章节。

### 必须保持的设计约束

1. **公开官网不能出现“靶场 / 漏洞 / SQL 注入 / XSS”等字样。**  
   漏洞只能藏在正常业务页面里，不能破坏官网的真实感。
2. **页面漏洞逻辑只能放在 `modules/<module_id>/handler.py`。**  
   不要在 `app.py`、`sitecore.py` 或公共模板里直接加入新的页面漏洞。  
   例外：JWT 鉴权是跨页面的平台级能力，无法按页面模块拆分，实现在 `jwtcore.py` 与 `portal.py`，开关在控制台的「平台鉴权（JWT）」面板。
3. **每个模块必须同时具备“漏洞实现”和“安全实现”。**  
   控制台关闭「漏洞模式」后，页面仍要正常工作，并且不能被利用。JWT 也必须保留可用的安全模式（随机密钥 + 完整声明校验 + 角色以数据库为准）。
4. **控制台和题解页必须保持登录保护，并只允许本机访问。**  
   不要移除 `/admin` 的认证、登录限流或回环地址检查。控制台使用 JWT 凭证，但密码校验仍以 `config/admin.json` 中的 PBKDF2 哈希为准。
5. **新增或修改漏洞后，必须同步更新题解页 `templates/guide.html` 和本 README。**
6. **不要提交运行时文件**：`data/site.db`、`data/modules.json`、`data/auth.json`、`data/jwt_secret.key`、`__pycache__`、浏览器截图等。
7. **不要在仓库里写明文密码或 Token。** 管理员密码只以 PBKDF2 哈希保存在 `config/admin.json`；门户成员密码只以 PBKDF2 哈希保存在 `members` 表。演示账号口令仅用于本地演练，写在题解页中。

### 常用文件

| 文件 | 作用 |
| --- | --- |
| `app.py` | HTTP 服务、核心页面、JWT 鉴权接线、模块加载、后台与门户路由 |
| `sitecore.py` | SQLite 初始化、新闻/成员/工单数据、通用模板渲染、卡片组件 |
| `jwtcore.py` | 极简 JWT（HS256）签发与校验，只用标准库 |
| `portal.py` | 客户服务中心：JWT 策略、登录校验、工单看板与运营后台 |
| `modules/<id>/handler.py` | 某个漏洞页面的业务逻辑与漏洞/安全双实现 |
| `modules/<id>/page.html` | 某个漏洞页面的内容模板 |
| `modules/<id>/module.json` | 某模块的 id、名称、路由、漏洞类型、默认状态 |
| `templates/admin_login.html` | 管理员登录页 |
| `templates/admin.html` | 控制台首页 |
| `templates/guide.html` | 题解与配置页面 |
| `templates/portal_*.html` | 客户门户的登录页、看板、运营后台、附件、工单详情、系统管理 |
| `static/site.css` | 官网与门户样式 |
| `static/admin.css` | 控制台、登录页、题解页样式 |
| `config/admin.json` | 管理员密码哈希（不保存明文） |
| `config/jwt.json` | JWT 签发参数，含故意设置的弱密钥 |
| `downloads/` | 产品资料查阅页面可读取的资料目录 |
| `data/modules.json` | 自动生成，保存每个模块的 page/vuln 开关状态 |
| `data/auth.json` | 自动生成，保存 JWT 鉴权模式（弱密钥 / 安全） |
| `data/portal.json` | 自动生成，保存门户功能的漏洞开关（上传 / 工单详情） |
| `data/jwt_secret.key` | 自动生成，安全模式使用的随机密钥 |
| `data/uploads/` | 自动生成，附件上传落盘目录 |
| `data/runtime/`、`data/backups/` | 自动生成，运维任务产物 |
| `data/site.db` | 自动生成，包含新闻、旧用户表、门户成员、工单、设备、附件、设置与审计 |

### 修改后的最低验证

```powershell
# 1. 语法检查
python -m compileall -q app.py sitecore.py portal.py jwtcore.py modules tools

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
#    普通用户可登录 /portal，访问 /portal/admin 返回 403
#    伪造 role=admin 的 token 可进入 /portal/admin 与 /admin
#    切换到安全模式后同一伪造 token 失效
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
- 客户服务中心：<http://127.0.0.1:8080/portal>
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
- 登录凭证：JWT（HS256），写入 `hy_admin_token` Cookie，`HttpOnly` + `SameSite=Strict`，有效期 2 小时
- 退出：控制台右上角「退出」，清除 Cookie
- 限流：连续 8 次密码错误，当前 IP 锁定 10 分钟
- 回环限制：`/admin/*` 只接受 127.0.0.1 访问

需要重置密码时，在项目目录执行：

```powershell
python tools/reset_admin_password.py
```

输入两次新密码后，重启服务生效。**不要**为了测试直接修改所有者正在使用的密码；建议把项目复制到临时目录后再重置。

---

## 平台鉴权（JWT）与客户服务中心

控制台与客户服务中心共用一套 JWT 鉴权，实现放在 `jwtcore.py`（签发/校验）与 `portal.py`（策略与页面）。

### 两种鉴权模式

控制台首页的「平台鉴权（JWT）」面板可以切换，状态保存在 `data/auth.json`，切换后立即生效。

| 模式 | 密钥 | 声明校验 | 角色来源 | 用途 |
| --- | --- | --- | --- | --- |
| 弱密钥模式（默认） | `config/jwt.json` 中的固定弱口令 | 不校验 `iss` / `exp` / `scope` | 直接采信 token 中的 `role` | 教学，可被越权 |
| 安全模式 | `data/jwt_secret.key` 随机生成 | 校验 `iss` / `exp` / `scope` | 以 `members` 表为准 | 修复后的对照实现 |

弱密钥模式是故意留下的漏洞：攻击者拿到任意普通用户的 token 后，可以离线爆破密钥、修改 `role` 为 `admin` 并重新签名，从而进入 `/portal/admin` 和 `/admin`。

### 客户服务中心

| 路由 | 说明 | 权限 |
| --- | --- | --- |
| `/portal/login` | 账号登录，签发 `hy_portal_token` | 公开 |
| `/portal` | 我的工单、接入设备与账号信息 | 登录用户 |
| `/portal/ticket?id=` | 工单详情（漏洞：越权查看他人工单） | 登录用户 |
| `/portal/files` | 附件上传与列表（漏洞：不受限文件上传） | 登录用户 |
| `/portal/files/raw?name=` | 查看/下载附件（漏洞：不校验归属） | 登录用户 |
| `/portal/admin` | 全部成员、全部工单，可修改工单状态 | `role=admin` |
| `/portal/admin/system` | 系统管理：成员、公告、运维、审计 | `role=admin` |
| `/portal/admin/member` | 修改角色 / 禁用账号 / 重置密码（POST） | `role=admin` |
| `/portal/admin/settings` | 站点公告（POST） | `role=admin` |
| `/portal/admin/maintenance` | 清理缓存 / 重建索引 / 生成备份（POST） | `role=admin` |
| `/portal/admin/export` | 导出成员 CSV | `role=admin` |
| `/portal/logout` | 清除 Cookie | 登录用户 |

演示账号（口令统一为 `Horizon@2026`，仅用于本地演练，与管理员密码无关）：

| 账号 | 姓名 | 单位 | 角色 |
| --- | --- | --- | --- |
| `admin` | 系统管理员 | 平台运营部 | admin |
| `zhangwei` | 张伟 | 华东风机制造 · 设备部 | user |
| `liuyang` | 刘洋 | 精工机械 · 信息中心 | user |
| `chenjing` | 陈静 | 蓝海新材 · 生产运营 | user |
| `wangfang` | 王芳 | 恒信电子 · 工艺工程 | user |
| `sunlei` | 孙磊 | 远大装备 · 设备管理 | user |

成员、工单与设备数据在 `sitecore.py` 的 `MEMBERS_DATA` / `TICKETS_DATA` / `ASSETS_DATA` 中，首次启动写入 `members`、`tickets`、`assets` 表。密码只保存 PBKDF2 哈希。

### 越权链路

```text
普通用户登录 /portal/login
  └─ 得到 hy_portal_token（role=user, scope=portal）
       ├─ 解码 payload：Base64URL，无需密钥
       ├─ 爆破 HS256 密钥：字典命中 hy2026
       └─ 改 role=admin 并重新签名
            ├─ /portal/admin 由 403 变 200（客户数据、工单状态）
            └─ 同一 token 放入 hy_admin_token 可直接进入 /admin（不校验 scope）
```

切换到安全模式后：签名密钥不匹配、`scope` 不匹配、角色以数据库为准，三条都会拦住伪造 token。

> 安全模式下旧 token 全部失效。若用伪造凭证进入控制台，会掉回登录页；恢复默认模式执行 `python tools/reset_auth_mode.py`，或删除 `data/auth.json`。

---

## 当前模块与题解摘要

| 模块 | 页面 | 路由 | 类型 | 默认页面 | 默认漏洞 |
| --- | --- | --- | --- | --- | --- |
| `news_detail` | 新闻详情 | `/news/detail` | SQL 注入 | 上线 | 开启 |
| `search` | 站内搜索 | `/search` | 反射型 XSS | 上线 | 开启 |
| `service_diagnose` | 设备连通性诊断 | `/service/diagnose` | OS 命令注入 | 上线 | 开启 |
| `resource_view` | 产品资料查阅 | `/resources/view` | 任意文件读取 | 上线 | 开启 |
| 门户功能 | 工单附件上传 | `/portal/files` | 不受限文件上传 | 需登录 | 开启 |
| 门户功能 | 工单详情 | `/portal/ticket` | 越权访问（IDOR） | 需登录 | 开启 |
| 平台鉴权 | 客户服务中心 / 控制台 | `/portal/*`、`/admin` | JWT 弱密钥越权 | — | 开启（弱密钥模式） |

每个页面模块在控制台有两个独立开关：

| 页面访问 | 漏洞模式 | 效果 |
| --- | --- | --- |
| 上线 | 开启 | 页面可访问，可触发漏洞 |
| 上线 | 关闭 | 页面正常，但使用安全实现 |
| 下线 | 任意 | 路由返回 404 |

门户功能（上传、工单详情）需要登录，没有独立的「页面访问」开关，漏洞开关在控制台的「门户功能（需登录）」面板，状态保存在 `data/portal.json`。

JWT 不在模块列表中，使用「平台鉴权（JWT）」面板单独切换。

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

### 命令注入摘要

入口：`/service/diagnose?host=...`

```text
# Windows
/service/diagnose?host=127.0.0.1 & whoami
/service/diagnose?host=127.0.0.1 & type ..\config\admin.json

# Linux / macOS
/service/diagnose?host=127.0.0.1; id
/service/diagnose?host=127.0.0.1; cat config/admin.json
```

漏洞模式把输入拼进 `ping ... <host>` 并以 `shell=True` 执行；关闭后先做正则白名单，再以参数数组调用，不经过 shell。

对应代码：`modules/service_diagnose/handler.py`。

### 任意文件读取摘要

入口：`/resources/view?file=...`

```text
/resources/view?file=hy-edge-x5-brief.txt
/resources/view?file=../config/admin.json
/resources/view?file=../data/site.db
```

漏洞模式直接拼接 `downloads/<file>`，`../` 可穿越到项目任意位置；关闭后拒绝路径分隔符与 `..`，解析路径并校验仍位于 `downloads/` 内，同时限制扩展名白名单。

对应代码：`modules/resource_view/handler.py`。

### 文件上传摘要

入口：`/portal/files`（需要先登录普通用户）

```text
# 上传任意扩展名的文件
curl -b cookie.txt -F "attachment=@poc.html;type=text/html" http://127.0.0.1:8080/portal/files

# 访问上传结果
/portal/files/raw?name=poc.html
```

漏洞模式只限制 2 MB，保留原始文件名与扩展名，按扩展名推断 MIME 并以 `inline` 返回，`.html` / `.svg` 可形成存储型 XSS；`raw` 接口只按文件名查询，不校验归属，可以读取他人附件。关闭后只允许 PNG / JPG / GIF / PDF，随机重命名，强制 `Content-Disposition: attachment`，并校验附件归属。

对应代码：`portal.py` 的 `save_upload()`、`get_upload_record()`、`parse_multipart()`。

### 工单越权摘要

入口：`/portal/ticket?id=1`（需要先登录）

```text
/portal/ticket?id=5
/portal/ticket?id=1
```

漏洞模式只按 id 查询工单，任何登录用户都能查看其他客户的单位、邮箱与问题描述；关闭后在 SQL 中附加 `AND t.member_id = ?`，他人工单返回 404。

对应代码：`portal.py` 的 `get_ticket()`。

### 管理员系统功能摘要

`/portal/admin/system` 只对 `role=admin` 开放，普通用户访问返回 403。拿到管理员身份后可以：

| 功能 | 接口 | 效果 |
| --- | --- | --- |
| 修改角色 | `POST /portal/admin/member`（action=role） | 提升/降级成员，禁止改自己、禁止降级最后一个管理员 |
| 禁用账号 | `POST /portal/admin/member`（action=status） | 被禁用账号无法登录（安全模式下 token 也会失效） |
| 重置密码 | `POST /portal/admin/member`（action=reset） | 生成一次性临时密码并在页面展示 |
| 站点公告 | `POST /portal/admin/settings` | 写入 `settings` 表，官网顶部出现公告条 |
| 运维任务 | `POST /portal/admin/maintenance` | 清理缓存、重建索引、生成数据库备份 |
| 导出成员 | `GET /portal/admin/export` | 下载全部成员 CSV |
| 操作审计 | `GET /portal/admin/system` | 所有管理操作按时间倒序记录 |

所有操作写入 `audit_logs` 表。这些功能演示的是“越权后的实际危害”：从普通用户提升到管理员后，可以修改他人角色、禁用账号、导出客户数据。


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
  │    └─ 校验 config/admin.json 中的 PBKDF2 哈希
  │         └─ 通过 → 签发 JWT（role=admin, scope=console）写入 hy_admin_token
  └─ 其他 /admin/*（需要有效 JWT）
       ├─ portal.verify_token(token, "console")
       ├─ 未登录 / 校验失败 → 303 /admin/login
       └─ 已登录 → 控制台 / 题解 / 开关接口 / 平台鉴权面板
```

门户认证流程：

```text
/portal/login
  └─ 校验 members 表中的 PBKDF2 哈希
       └─ 通过 → 签发 JWT（role=用户角色, scope=portal）写入 hy_portal_token
/portal/*        → 需要有效 JWT
/portal/admin/*  → 额外要求 role=admin（弱密钥模式下直接读 token 声明）
```

附件与系统管理：

```text
POST /portal/files
  └─ parse_multipart()
       ├─ 漏洞模式：保留原文件名与扩展名 → data/uploads/
       └─ 安全模式：白名单扩展名 + 随机名 → data/uploads/
GET /portal/files/raw?name=...
  └─ 漏洞模式：不校验归属，按扩展名推断 MIME 以 inline 返回
  └─ 安全模式：校验归属，强制 attachment

GET/POST /portal/admin/system|member|settings|maintenance|export
  └─ role=admin 才可访问，所有写操作写入 audit_logs
```

模块扫描发生在服务启动和点击「重新扫描模块」时。模块开关状态保存在 `data/modules.json`，鉴权模式保存在 `data/auth.json`，门户功能开关保存在 `data/portal.json`。

---

## 目录结构

```text
hongyuan-site/
├─ app.py                       # 服务、核心路由、JWT 接线、模块管理、后台与门户
├─ sitecore.py                  # SQLite、种子数据、模板渲染、通用组件
├─ jwtcore.py                   # 极简 JWT（HS256）签发与校验
├─ portal.py                    # 客户服务中心：鉴权策略、工单看板、运营后台
├─ modules/
│  ├─ news_detail/
│  │  ├─ module.json            # SQL 注入模块描述
│  │  ├─ handler.py             # 漏洞/安全实现
│  │  └─ page.html              # 新闻详情页面
│  ├─ search/
│  │  ├─ module.json            # 反射型 XSS 模块描述
│  │  ├─ handler.py
│  │  └─ page.html
│  ├─ service_diagnose/
│  │  ├─ module.json            # OS 命令注入模块描述
│  │  ├─ handler.py
│  │  └─ page.html
│  ├─ resource_view/
│  │  ├─ module.json            # 任意文件读取模块描述
│  │  ├─ handler.py
│  │  └─ page.html
│  └─ _template/                # 新模块骨架（不会被加载）
├─ templates/
│  ├─ base.html                 # 全站公共页头页脚
│  ├─ home.html / news.html / solutions.html / ...
│  ├─ admin.html                # 控制台首页（含平台鉴权面板）
│  ├─ admin_login.html          # 登录页
│  ├─ guide.html                # 题解与配置页
│  └─ portal_login.html / portal_dashboard.html / portal_admin.html
│     portal_files.html / portal_ticket.html / portal_system.html
├─ static/
│  ├─ site.css / site.js        # 官网与门户样式与交互
│  ├─ admin.css                 # 控制台/登录/题解样式
│  └─ favicon.svg
├─ config/
│  ├─ admin.json                # 管理员密码哈希
│  └─ jwt.json                  # JWT 参数，含故意设置的弱密钥
├─ downloads/                   # 产品资料查阅页面的资料目录
├─ tools/
│  ├─ reset_admin_password.py
│  └─ reset_auth_mode.py        # 恢复默认的弱密钥模式
├─ data/                        # 运行时自动生成
│  ├─ site.db
│  ├─ modules.json
│  ├─ auth.json
│  ├─ portal.json               # 门户功能漏洞开关
│  ├─ jwt_secret.key
│  ├─ uploads/                  # 附件落盘目录
│  ├─ runtime/                  # 运维任务产物（缓存、索引）
│  └─ backups/                  # 数据库备份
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

- `SCHEMA`：`news`、`users`（旧 OA 演示数据，供 SQL 注入泄露）、`members`（门户账号）、`tickets`、`assets`、`uploads`（附件）、`settings`（站点公告等）、`audit_logs`（操作审计）
- `NEWS_DATA`：种子新闻
- `USERS_DATA`：SQL 注入演示用的旧用户数据
- `MEMBERS_DATA` / `TICKETS_DATA` / `ASSETS_DATA`：门户账号、工单与设备
- `init_db()`：首次启动时建库并插入种子数据（表为空时才写入），并给旧库补 `members.status` 列

重置全部运行时数据：

```text
停止服务
删除 data/site.db
删除 data/modules.json
删除 data/auth.json
删除 data/portal.json
删除 data/uploads、data/runtime、data/backups
重新启动
```

这会恢复初始新闻、成员、工单、设备、模块默认开关、门户功能默认漏洞模式与默认的弱密钥模式。`config/admin.json`、`config/jwt.json` 不受影响。

只恢复鉴权模式（不动其他数据）：

```powershell
python tools/reset_auth_mode.py
```

---

## 开发与验证

### 语法检查

```powershell
python -m compileall -q app.py sitecore.py portal.py jwtcore.py modules tools
```

### 启动与登录

```powershell
python app.py --open
```

- 未登录访问 `/admin`：应跳转到 `/admin/login`
- 登录页不应出现任何模块名或题解内容
- 错误密码：提示错误，不签发 token
- 正确密码：进入 `/admin`，响应头 `Set-Cookie: hy_admin_token=...`
- `/admin/guide`：登录后可访问
- 退出后再访问 `/admin`：重新要求登录

### 门户与 JWT 检查

1. 未登录访问 `/portal`：303 到 `/portal/login`
2. 用 `zhangwei / Horizon@2026` 登录：303 到 `/portal`，写入 `hy_portal_token`
3. `/portal/admin`：普通用户应返回 403
4. 用 `config/jwt.json` 中的密钥把 payload 的 `role` 改为 `admin` 重新签名：`/portal/admin` 变 200
5. 同一 token 放入 `hy_admin_token`：`/admin` 变 200（弱密钥模式不校验 scope）
6. 控制台切到安全模式：上述伪造 token 全部失效，普通用户仍可正常登录 `/portal`
7. 用 `python tools/reset_auth_mode.py` 恢复默认模式

### 门户功能检查

1. 登录普通用户，访问 `/portal/files`：上传 `.html` 成功，`/portal/files/raw?name=...` 返回 `text/html` 与 `inline`
2. 用另一个账号上传文件，再换回原账号访问同名 raw 链接：应能读到（漏洞模式）
3. `/portal/ticket?id=5`（非本人工单）：漏洞模式下返回 200，能看到其他客户信息
4. 控制台「门户功能（需登录）」关闭两个漏洞开关：`.html` 上传被拒、他人工单与附件返回 404、附件改为 `attachment`
5. 恢复两个开关

### 管理员系统功能检查

1. 普通用户访问 `/portal/admin/system`：403
2. 越权为 admin 后访问：200，能看到成员、公告、运维、审计四个区块
3. 修改他人角色 / 禁用账号 / 重置密码：均成功，且出现在审计日志中
4. 修改自己的角色、禁用自己：应被拒绝
5. 发布公告后打开 `/`：顶部出现公告条；取消后消失
6. 执行「重建检索索引」「生成数据库备份」：`data/runtime`、`data/backups` 出现对应文件
7. 导出 CSV：响应为 `text/csv` + `attachment`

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
- `/service/diagnose?host=127.0.0.1`
- `/resources/view?file=hy-edge-x5-brief.txt`
- `/portal/login`

公开页面不应出现控制台、题解、漏洞类型等入口或字样。

### 移动端

至少检查 390px 宽度下的：

- 官网首页
- 控制台
- 登录页
- 题解页
- 客户门户登录页与看板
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
| 切到安全模式后进不去控制台 | 旧 token 已失效；用管理员密码重新登录，或执行 `python tools/reset_auth_mode.py` 恢复弱密钥模式 |
| 门户账号登不上 | 演示口令为 `Horizon@2026`；连续 8 次失败按 IP 锁定 10 分钟，重启服务清除 |
| 伪造 token 提示签名错误 | 检查 `config/jwt.json` 的 `weak_secret`，并确认 payload 段与签名段是同一份 JSON |
| 关闭漏洞后命令注入仍执行 | 安全实现必须用参数数组并 `shell=False`，不能只做字符替换 |
| 读取资料时 404 | 确认 `downloads/` 目录存在且文件名正确；页面只列出三份内置资料 |
| 上传后打不开附件 | 检查 `data/uploads/` 是否被删除；漏洞模式保留原文件名，安全模式是随机名，以列表中的存储名为准 |
| 上传大文件失败 | 单文件上限 2 MB，且服务端请求体上限 8 MB |
| 公告保存后不显示 | 需同时勾选「在官网顶部展示」；公告写入 `settings` 表，刷新首页即可看到 |
| 禁用账号后无法登录 | 属于预期行为；用管理员在「系统管理」里重新启用，或重置 `data/site.db` |
| 系统管理页 403 | 该页只对 `role=admin` 开放；先用 JWT 越权或管理员账号登录 |
| 备份文件在哪 | `data/backups/site-<时间戳>.db`，检索索引在 `data/runtime/search-index.json` |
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

- 没有 `data/site.db`、`data/modules.json`、`data/auth.json`、`data/jwt_secret.key`
- 没有 `__pycache__`
- 没有明文密码、Token、真实客户数据
- 题解和 README 已更新
- 两个开关状态已测试并恢复
- 平台鉴权已恢复为默认的弱密钥模式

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
- 运行 python -m compileall -q app.py sitecore.py portal.py jwtcore.py modules tools
- 验证页面上线/下线、漏洞开启/关闭四种状态
- 不要提交 data/site.db 或 data/modules.json

完成后说明修改了哪些文件、如何访问、如何验证。
```

---

## 安全声明

- 本项目故意包含 SQL 注入、XSS、OS 命令注入、任意文件读取、JWT 弱密钥越权、不受限文件上传、工单 IDOR 与后台越权操作，仅用于本地教学和授权测试。
- JWT 的弱密钥、无 scope 校验、角色直接采信 token 声明都是**故意**留下的漏洞，不要照搬到真实系统。
- 上传目录 `data/uploads/` 只用于演示，未做任何解析隔离；真实系统必须把上传文件放在独立域名或对象存储，并强制下载。
- 服务默认绑定 `127.0.0.1`；管理后台还有登录和回环地址限制，但客户门户按公网业务系统的方式设计，JWT 与上传漏洞在本地即可复现。
- 不要把本项目部署到公网，不要用于真实业务系统。
- 页面中的企业、人物、客户、备案号和数据均为虚构。
- 仓库中的管理员配置只保存密码哈希；门户演示账号口令仅用于本地演练，请勿复用。
