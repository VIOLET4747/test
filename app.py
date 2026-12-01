#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
泓远智联企业官网（本地演示站点）

- 对外是一个完整的企业官网
- 页面漏洞以独立模块放在 modules/ 下，可在 /admin 中随时开关
- 默认只监听 127.0.0.1，请勿直接部署到公网
"""

import html
import hashlib
import hmac
import importlib.util
import json
import mimetypes
import os
import socket
import sqlite3
import sys
import threading
import time
import traceback
import urllib.request
import webbrowser
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote, unquote, urlparse

import portal
import sitecore
from sitecore import (
    BASE_DIR,
    CATEGORIES,
    DATA_DIR,
    ICONS,
    NAV_ITEMS,
    SITE_DESC,
    SITE_NAME,
    SOLUTIONS,
    STATIC_DIR,
    TEMPLATE_DIR,
    featured_news_card,
    fmt_date,
    get_db,
    init_db,
    news_card,
    page_error,
    render_page,
    solution_card,
)

MODULES_DIR = BASE_DIR / "modules"
MODULE_STATE_PATH = DATA_DIR / "modules.json"

CONFIG_DIR = BASE_DIR / "config"
ADMIN_CONFIG_PATH = CONFIG_DIR / "admin.json"
ADMIN_SESSION_TTL = 2 * 60 * 60
ADMIN_COOKIE_NAME = "hy_admin_token"
PORTAL_COOKIE_NAME = "hy_portal_token"
ADMIN_LOGIN_WINDOW = 10 * 60
ADMIN_LOGIN_MAX_FAILURES = 8

ADMIN_CREDENTIALS = None
ADMIN_LOGIN_FAILURES = {}
PORTAL_LOGIN_FAILURES = {}
AUTH_LOCK = threading.Lock()


def load_admin_credentials():
    global ADMIN_CREDENTIALS
    try:
        config = json.loads(ADMIN_CONFIG_PATH.read_text(encoding="utf-8"))
        if config.get("algorithm") != "pbkdf2_sha256":
            raise ValueError("不支持的密码算法")
        if not config.get("username") or not config.get("salt") or not config.get("password_hash"):
            raise ValueError("管理员配置不完整")
        int(config["iterations"])
        ADMIN_CREDENTIALS = config
        return True
    except Exception as exc:
        ADMIN_CREDENTIALS = None
        print("警告：管理员登录配置不可用（%s）" % exc)
        return False


def verify_admin_credentials(username, password):
    config = ADMIN_CREDENTIALS
    if not config:
        return False
    try:
        salt = bytes.fromhex(str(config["salt"]))
        iterations = int(config["iterations"])
        expected = str(config["password_hash"])
        digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)
        username_ok = hmac.compare_digest(username, str(config["username"]))
        password_ok = hmac.compare_digest(digest.hex(), expected)
        return username_ok and password_ok
    except (ValueError, TypeError):
        return False


def admin_identity(token):
    """控制台身份：JWT 校验通过且角色为 admin 才算登录。"""
    identity = portal.verify_token(token, "console")
    if not identity or identity.get("role") != "admin":
        return None
    return identity


def login_is_locked(failures, client_ip):
    now = time.time()
    with AUTH_LOCK:
        attempts = [stamp for stamp in failures.get(client_ip, []) if now - stamp < ADMIN_LOGIN_WINDOW]
        failures[client_ip] = attempts
        return len(attempts) >= ADMIN_LOGIN_MAX_FAILURES


def record_login_failure(failures, client_ip):
    with AUTH_LOCK:
        failures.setdefault(client_ip, []).append(time.time())


def clear_login_failures(failures, client_ip):
    with AUTH_LOCK:
        failures.pop(client_ip, None)


# ---------------------------------------------------------------------------
# 漏洞页面模块
# ---------------------------------------------------------------------------


class SiteModule:
    def __init__(self, directory, manifest, handler, page_enabled, vuln_enabled):
        self.directory = directory
        self.id = manifest["id"]
        self.name = manifest["name"]
        self.route = manifest["route"]
        self.vuln_type = manifest.get("vuln_type", "未分类")
        self.vuln_short = manifest.get("vuln_short", "—")
        self.description = manifest.get("description", "")
        self.handler = handler
        self.page_enabled = page_enabled
        self.vuln_enabled = vuln_enabled

    def handle(self, query):
        result = self.handler.handle(query, self.vuln_enabled)
        if result is None:
            return None, 404
        if isinstance(result, tuple):
            return result
        return result, 200


class ModuleManager:
    """扫描 modules/*/module.json，加载处理程序并持久化开关状态。"""

    def __init__(self, root):
        self.root = Path(root)
        self.modules = []
        self.by_route = {}
        self.load_errors = []
        self.load()

    def load(self):
        self.root.mkdir(parents=True, exist_ok=True)
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        states = {}
        if MODULE_STATE_PATH.exists():
            try:
                states = json.loads(MODULE_STATE_PATH.read_text(encoding="utf-8"))
            except (ValueError, OSError):
                states = {}

        modules = []
        by_route = {}
        errors = []
        seen_ids = set()
        for manifest_path in sorted(self.root.glob("*/module.json")):
            directory = manifest_path.parent
            if directory.name.startswith("_") or directory.name.startswith("."):
                continue
            try:
                manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
                for key in ("id", "name", "route"):
                    if not manifest.get(key):
                        raise ValueError("module.json 缺少字段 %s" % key)
                module_id = str(manifest["id"])
                route = str(manifest["route"])
                if not route.startswith("/"):
                    raise ValueError("route 必须以 / 开头")
                if module_id in seen_ids:
                    raise ValueError("模块 id 重复：%s" % module_id)
                if route in by_route:
                    raise ValueError("路由重复：%s" % route)
                handler_path = directory / "handler.py"
                if not handler_path.is_file():
                    raise ValueError("缺少 handler.py")

                spec = importlib.util.spec_from_file_location("hy_module_%s" % module_id, handler_path)
                if spec is None or spec.loader is None:
                    raise ValueError("无法加载 handler.py")
                handler = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(handler)
                if not hasattr(handler, "handle"):
                    raise ValueError("handler.py 需要提供 handle(query, enabled)")

                raw_state = states.get(module_id)
                default_vuln = bool(manifest.get("default_enabled", True))
                default_page = bool(manifest.get("default_page_enabled", True))
                # 兼容旧版只保存 true/false 的状态文件。
                if isinstance(raw_state, dict):
                    page_enabled = bool(raw_state.get("page", default_page))
                    vuln_enabled = bool(raw_state.get("vuln", default_vuln))
                elif isinstance(raw_state, bool):
                    page_enabled = default_page
                    vuln_enabled = raw_state
                else:
                    page_enabled = default_page
                    vuln_enabled = default_vuln

                module = SiteModule(
                    directory, manifest, handler, page_enabled, vuln_enabled
                )
                modules.append(module)
                by_route[route] = module
                seen_ids.add(module_id)
            except Exception as exc:  # 单个模块出错不影响站点其他页面
                errors.append({"folder": directory.name, "reason": str(exc)})
                traceback.print_exc()

        self.modules = modules
        self.by_route = by_route
        self.load_errors = errors
        self.save_states()

    def save_states(self):
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        payload = {
            module.id: {"page": module.page_enabled, "vuln": module.vuln_enabled}
            for module in self.modules
        }
        tmp = MODULE_STATE_PATH.with_suffix(".tmp")
        tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        tmp.replace(MODULE_STATE_PATH)

    def match(self, route):
        return self.by_route.get(route)

    def get(self, module_id):
        for module in self.modules:
            if module.id == module_id:
                return module
        return None

    def set_page_enabled(self, module_id, enabled):
        module = self.get(module_id)
        if module is None:
            return False
        module.page_enabled = bool(enabled)
        self.save_states()
        return True

    def set_vuln_enabled(self, module_id, enabled):
        module = self.get(module_id)
        if module is None:
            return False
        module.vuln_enabled = bool(enabled)
        self.save_states()
        return True

    def reload(self):
        self.load()

    @property
    def page_count(self):
        return sum(1 for module in self.modules if module.page_enabled)

    @property
    def vuln_count(self):
        return sum(1 for module in self.modules if module.vuln_enabled)


# ---------------------------------------------------------------------------
# 页面构建
# ---------------------------------------------------------------------------


def page_home():
    conn = get_db()
    try:
        rows = conn.execute(
            "SELECT id, title, category, published_at, summary, cover FROM news "
            "ORDER BY published_at DESC LIMIT 3"
        ).fetchall()
    finally:
        conn.close()
    cards = "".join(news_card(row) for row in rows)
    return render_page(
        "home.html",
        title="工业智能平台与解决方案提供商",
        description=SITE_DESC,
        active="home",
        body_class="page-home",
        news_cards=cards,
        icon_factory=ICONS["factory"],
        icon_platform=ICONS["platform"],
        icon_energy=ICONS["energy"],
    )


def page_solutions():
    blocks = []
    for idx, item in enumerate(SOLUTIONS, start=1):
        points = "".join("<li>%s</li>" % html.escape(p) for p in item["points"])
        blocks.append(
            f"""
<article class="solution-detail" id="{item["slug"]}" data-reveal>
  <div class="solution-detail-copy">
    <span class="solution-icon solution-icon-lg">{ICONS[item["icon"]]}</span>
    <p class="section-kicker">{html.escape(item["en"])}</p>
    <h2>{html.escape(item["title"])}</h2>
    <p class="section-lede">{html.escape(item["desc"])}</p>
    <ul class="feature-list">{points}</ul>
    <p class="scene-line"><span>适用场景</span>{html.escape(item["scene"])}</p>
    <a class="btn btn-dark" href="/contact">获取行业方案 <span aria-hidden="true">→</span></a>
  </div>
  <aside class="solution-detail-visual">
    <div class="solution-visual-grid"></div>
    <span class="solution-visual-label">CUSTOMER OUTCOME</span>
    <strong>{html.escape(item["metric"])}</strong>
    <p>来自泓远智联已交付项目的平均改善数据，具体效果因场景而异。</p>
    <div class="solution-visual-foot"><span>0{idx}</span><span>HORIZON / FIELD PROVEN</span></div>
  </aside>
</article>"""
        )
    return render_page(
        "solutions.html",
        title="解决方案",
        description="面向智能工厂、工业物联网、能源管理与设备预测性维护的行业解决方案。",
        active="solutions",
        body_class="page-solutions",
        solution_blocks="".join(blocks),
    )


def page_news(query):
    cat = query.get("cat", ["全部"])[0]
    conn = get_db()
    try:
        total = conn.execute("SELECT COUNT(*) FROM news").fetchone()[0]
        counts = {
            row["category"]: row["c"]
            for row in conn.execute("SELECT category, COUNT(*) AS c FROM news GROUP BY category").fetchall()
        }
        if cat and cat != "全部":
            rows = conn.execute(
                "SELECT id, title, category, published_at, summary, cover FROM news "
                "WHERE category = ? ORDER BY published_at DESC",
                (cat,),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT id, title, category, published_at, summary, cover FROM news "
                "ORDER BY published_at DESC"
            ).fetchall()
    finally:
        conn.close()

    tabs = [
        '<a class="filter-tab%s" href="/news">全部 <span>%d</span></a>'
        % (" is-active" if cat == "全部" else "", total)
    ]
    for name in CATEGORIES:
        active = " is-active" if cat == name else ""
        tabs.append(
            '<a class="filter-tab%s" href="/news?cat=%s">%s <span>%d</span></a>'
            % (active, quote(name), html.escape(name), counts.get(name, 0))
        )

    if rows:
        featured = featured_news_card(rows[0])
        rest = rows[1:]
        if rest:
            listing = featured + '<div class="news-grid">' + "".join(news_card(row) for row in rest) + "</div>"
        else:
            listing = featured
        count_text = "共 %d 条资讯" % len(rows)
    else:
        listing = """
<div class="empty-state">
  <p class="empty-mark">HY</p>
  <h2>该分类暂无内容</h2>
  <p>我们正在整理更多行业实践与公司动态，欢迎稍后再来。</p>
  <a class="btn btn-dark" href="/news">查看全部资讯</a>
</div>"""
        count_text = "暂无资讯"

    return render_page(
        "news.html",
        title="新闻中心",
        description="了解泓远智联的公司动态、产品发布与工业智能行业洞察。",
        active="news",
        body_class="page-news",
        filter_tabs="".join(tabs),
        news_listing=listing,
        count_text=count_text,
    )


def page_about():
    return render_page(
        "about.html",
        title="关于我们",
        description="泓远智联成立于 2012 年，总部位于上海张江，专注于工业智能平台与制造数字化解决方案。",
        active="about",
        body_class="page-about",
    )


def page_contact(query):
    sent = query.get("sent", ["0"])[0] == "1"
    error = query.get("error", ["0"])[0] == "1"
    banner = ""
    if sent:
        banner = """
<div class="form-banner is-success" role="status">
  <strong>留言已提交</strong>
  <span>感谢您的关注，我们的行业顾问将在 1 个工作日内与您联系。</span>
</div>"""
    elif error:
        banner = """
<div class="form-banner is-error" role="alert">
  <strong>请补充联系信息</strong>
  <span>请填写您的姓名，并至少留下电话或邮箱，以便我们与您取得联系。</span>
</div>"""
    return render_page(
        "contact.html",
        title="联系我们",
        description="联系泓远智联行业顾问，预约产品演示或获取智能制造解决方案。",
        active="contact",
        body_class="page-contact",
        form_banner=banner,
    )


def page_privacy():
    return render_page(
        "privacy.html",
        title="隐私政策",
        description="泓远智联隐私政策与法律声明。",
        active="",
        body_class="page-legal",
    )


def page_sitemap():
    links = [
        ("首页", "/"),
        ("解决方案", "/solutions"),
        ("智能工厂", "/solutions#factory"),
        ("工业物联网平台", "/solutions#iiot"),
        ("能源与碳管理", "/solutions#energy"),
        ("设备预测性维护", "/solutions#maintenance"),
        ("新闻中心", "/news"),
        ("关于我们", "/about"),
        ("联系我们", "/contact"),
        ("隐私政策", "/privacy"),
    ]
    rows = "".join('<li><a href="%s">%s</a></li>' % (href, html.escape(label)) for label, href in links)
    return render_page(
        "sitemap.html",
        title="网站地图",
        description="泓远智联网站地图。",
        active="",
        body_class="page-legal",
        sitemap_items=rows,
    )


def admin_banner(query):
    if query.get("saved", ["0"])[0] == "1":
        return '<div class="admin-toast is-success">模块设置已保存，立即生效。</div>'
    if query.get("reloaded", ["0"])[0] == "1":
        return '<div class="admin-toast is-success">已重新扫描 modules/ 目录。</div>'
    if query.get("auth", ["0"])[0] == "1":
        return '<div class="admin-toast is-success">平台鉴权模式已切换，已重新签发当前登录凭证。</div>'
    if query.get("error", ["0"])[0] == "1":
        return '<div class="admin-toast is-error">操作失败：未找到指定模块。</div>'
    return ""


def admin_auth_panel():
    """控制台中的「平台鉴权」卡片。JWT 属于平台级能力，不按页面模块拆分。"""
    vuln = portal.auth_vuln_enabled()
    state_class = "is-on" if vuln else "is-off"
    state_text = "弱密钥模式" if vuln else "安全模式"
    next_value = "0" if vuln else "1"
    if vuln:
        detail = (
            "使用 <code>config/jwt.json</code> 中的固定密钥签名，且不校验 <code>iss</code> / "
            "<code>exp</code> / <code>scope</code>，角色直接采信 token 中的 <code>role</code> 声明。"
            "控制台与客户门户共用同一套密钥。"
        )
        action = "切换到安全模式"
    else:
        detail = (
            "使用首次启动时随机生成的密钥签名，校验 <code>iss</code> / <code>exp</code> / "
            "<code>scope</code>，且角色以数据库为准。篡改 token 或跨 scope 使用都会失败。"
        )
        action = "切换到弱密钥模式"
    return f"""
<section class="admin-panel">
  <div class="admin-panel-head">
    <div>
      <h2>平台鉴权（JWT）</h2>
      <p>控制台与客户服务中心共用一套 JWT 鉴权，切换后立即生效。</p>
    </div>
    <span class="admin-legend"><i class="is-on"></i>弱密钥 <i class="is-off"></i>安全</span>
  </div>
  <div class="module-list">
    <article class="module-card">
      <div class="module-main">
        <div class="module-title-line">
          <span class="vuln-badge">JWT</span>
          <h2>登录凭证签名策略</h2>
          <span class="module-state {state_class}"><i></i>{state_text}</span>
        </div>
        <p class="module-route"><code>config/jwt.json</code><span>HS256 · 有效期 2 小时</span></p>
        <p class="module-desc">{detail}</p>
      </div>
      <div class="module-side">
        <div class="module-switch-group">
          <span class="switch-caption">鉴权<small>{state_text}</small></span>
          <form method="post" action="/admin/auth">
            <input type="hidden" name="enabled" value="{next_value}">
            <button class="switch {state_class}" type="submit" aria-label="{action}" title="{action}"><span></span></button>
          </form>
        </div>
        <a class="module-link" href="/portal" target="_blank" rel="noopener">打开客户门户 ↗</a>
      </div>
    </article>
  </div>
</section>"""


def admin_portal_panel():
    """控制台中的「门户功能」卡片：登录后才能访问的页面功能。"""
    cards = []
    for feature in portal.FEATURES:
        vuln = portal.feature_vuln(feature["id"])
        state_class = "is-on" if vuln else "is-off"
        state_text = "漏洞已开启" if vuln else "安全实现"
        next_value = "0" if vuln else "1"
        action = (
            "关闭 %s 的漏洞模式" % feature["name"]
            if vuln
            else "开启 %s 的漏洞模式" % feature["name"]
        )
        cards.append(
            f"""
<article class="module-card">
  <div class="module-main">
    <div class="module-title-line">
      <span class="vuln-badge">{html.escape(feature["vuln_short"])}</span>
      <h2>{html.escape(feature["name"])}</h2>
      <span class="module-state {state_class}"><i></i>{state_text}</span>
    </div>
    <p class="module-route"><code>{html.escape(feature["route"])}</code><span>{html.escape(feature["vuln_type"])}</span></p>
    <p class="module-desc">{html.escape(feature["description"])}</p>
  </div>
  <div class="module-side">
    <div class="module-switch-group">
      <span class="switch-caption">漏洞<small>{state_text}</small></span>
      <form method="post" action="/admin/portal-feature">
        <input type="hidden" name="id" value="{html.escape(feature["id"])}">
        <input type="hidden" name="enabled" value="{next_value}">
        <button class="switch {state_class}" type="submit" aria-label="{html.escape(action)}" title="{html.escape(action)}"><span></span></button>
      </form>
    </div>
    <a class="module-link" href="{html.escape(feature["route"])}" target="_blank" rel="noopener">打开页面 ↗</a>
  </div>
</article>"""
        )
    return """
<section class="admin-panel">
  <div class="admin-panel-head">
    <div>
      <h2>门户功能（需登录）</h2>
      <p>客户服务中心中登录后才能访问的功能，同样提供漏洞/安全两套实现。</p>
    </div>
    <span class="admin-legend"><i class="is-on"></i>开启 <i class="is-off"></i>关闭</span>
  </div>
  <div class="module-list">
    %s
  </div>
</section>""" % "".join(cards)


def admin_module_rows(manager):
    rows = []
    for module in manager.modules:
        page_on = module.page_enabled
        vuln_on = module.vuln_enabled
        page_next = "0" if page_on else "1"
        vuln_next = "0" if vuln_on else "1"
        page_class = "is-on" if page_on else "is-off"
        vuln_class = "is-on" if vuln_on else "is-off"
        page_text = "页面已上线" if page_on else "页面已下线"
        vuln_text = "漏洞已开启" if vuln_on else "安全实现"
        page_aria = "下线 %s 页面" % module.name if page_on else "上线 %s 页面" % module.name
        vuln_aria = "关闭 %s 的漏洞模式" % module.name if vuln_on else "开启 %s 的漏洞模式" % module.name
        if page_on:
            page_link = '<a class="module-link" href="%s" target="_blank" rel="noopener">打开页面 ↗</a>' % html.escape(module.route)
        else:
            page_link = '<span class="module-link is-disabled">页面已下线</span>'
        rows.append(
            f"""
<article class="module-card">
  <div class="module-main">
    <div class="module-title-line">
      <span class="vuln-badge">{html.escape(module.vuln_short)}</span>
      <h2>{html.escape(module.name)}</h2>
      <span class="module-state {page_class}"><i></i>{page_text}</span>
    </div>
    <p class="module-route"><code>{html.escape(module.route)}</code><span>{html.escape(module.vuln_type)}</span></p>
    <p class="module-desc">{html.escape(module.description)}</p>
  </div>
  <div class="module-side">
    <div class="module-switch-group">
      <span class="switch-caption">页面<small>{page_text}</small></span>
      <form method="post" action="/admin/toggle">
        <input type="hidden" name="id" value="{html.escape(module.id)}">
        <input type="hidden" name="kind" value="page">
        <input type="hidden" name="enabled" value="{page_next}">
        <button class="switch {page_class}" type="submit" aria-label="{html.escape(page_aria)}" title="{html.escape(page_aria)}"><span></span></button>
      </form>
    </div>
    <div class="module-switch-group">
      <span class="switch-caption">漏洞<small>{vuln_text}</small></span>
      <form method="post" action="/admin/toggle">
        <input type="hidden" name="id" value="{html.escape(module.id)}">
        <input type="hidden" name="kind" value="vuln">
        <input type="hidden" name="enabled" value="{vuln_next}">
        <button class="switch {vuln_class}" type="submit" aria-label="{html.escape(vuln_aria)}" title="{html.escape(vuln_aria)}"><span></span></button>
      </form>
    </div>
    {page_link}
  </div>
</article>"""
        )
    if not rows:
        rows.append('<div class="admin-empty">modules/ 目录下还没有可用模块。</div>')
    return "".join(rows)


def page_guide():
    return (TEMPLATE_DIR / "guide.html").read_text(encoding="utf-8")


def page_admin_login(query):
    if query.get("locked", ["0"])[0] == "1":
        banner = """
<div class="login-alert is-error" role="alert">
  <strong>登录尝试过于频繁</strong>
  <span>请等待 10 分钟后再试，或重启服务清除限制。</span>
</div>"""
    elif query.get("error", ["0"])[0] == "1":
        banner = """
<div class="login-alert is-error" role="alert">
  <strong>账号或密码不正确</strong>
  <span>请检查输入，连续失败 8 次将暂时锁定登录。</span>
</div>"""
    else:
        banner = ""
    return render_standalone("admin_login.html", login_banner=banner)


def render_standalone(template, **context):
    text = (TEMPLATE_DIR / template).read_text(encoding="utf-8")
    for key, value in context.items():
        text = text.replace("{{" + key + "}}", str(value))
    return text


def page_admin(query, manager):
    errors = ""
    if manager.load_errors:
        items = "".join(
            "<li><strong>%s</strong>：%s</li>" % (html.escape(item["folder"]), html.escape(item["reason"]))
            for item in manager.load_errors
        )
        errors = '<div class="admin-errors"><strong>部分模块加载失败</strong><ul>%s</ul></div>' % items
    return render_standalone(
        "admin.html",
        module_rows=admin_module_rows(manager),
        module_count=len(manager.modules),
        page_count=manager.page_count,
        vuln_count=manager.vuln_count,
        auth_panel=admin_auth_panel(),
        portal_panel=admin_portal_panel(),
        admin_banner=admin_banner(query),
        load_errors=errors,
    )


# ---------------------------------------------------------------------------
# HTTP 服务
# ---------------------------------------------------------------------------


class SiteHandler(BaseHTTPRequestHandler):
    server_version = "HorizonSite/1.0"
    protocol_version = "HTTP/1.1"
    manager = None  # 在 main() 中注入

    def do_GET(self):
        self._handle("GET")

    def do_POST(self):
        self._handle("POST")

    def log_message(self, fmt, *args):
        try:
            sys.stdout.write("[%s] %s\n" % (self.log_date_time_string(), fmt % args))
        except Exception:
            pass

    def _is_local(self):
        return self.client_address[0] in ("127.0.0.1", "::1", "localhost")

    def _handle(self, method):
        parsed = urlparse(self.path)
        path = unquote(parsed.path)
        query = parse_qs(parsed.query, keep_blank_values=True)
        try:
            if path.startswith("/static/"):
                self._serve_static(path)
                return
            if path == "/favicon.ico":
                self._serve_static("/static/favicon.svg")
                return

            if path == "/admin" or path.startswith("/admin/"):
                if not self._is_local():
                    self._send_html(404, page_error(404))
                    return
                self._handle_admin(method, path, query)
                return

            if path == "/portal" or path.startswith("/portal/"):
                self._handle_portal(method, path, query)
                return

            if method == "POST":
                if path == "/contact":
                    self._handle_contact()
                else:
                    self._send_html(405, page_error(404))
                return

            module = self.manager.match(path)
            if module is not None:
                if not module.page_enabled:
                    self._send_html(404, page_error(404))
                    return
                result = module.handle(query)
                if result is None:
                    self._send_html(404, page_error(404))
                    return
                body, status = result
                if body is None:
                    self._send_html(404, page_error(404))
                else:
                    self._send_html(status, body)
                return

            if path == "/":
                self._send_html(200, page_home())
            elif path == "/solutions":
                self._send_html(200, page_solutions())
            elif path == "/news":
                self._send_html(200, page_news(query))
            elif path == "/about":
                self._send_html(200, page_about())
            elif path == "/contact":
                self._send_html(200, page_contact(query))
            elif path == "/privacy":
                self._send_html(200, page_privacy())
            elif path == "/sitemap":
                self._send_html(200, page_sitemap())
            else:
                self._send_html(404, page_error(404))
        except (BrokenPipeError, ConnectionResetError):
            return
        except Exception:
            traceback.print_exc()
            try:
                self._send_html(500, page_error(500))
            except (BrokenPipeError, ConnectionResetError):
                pass

    def _handle_admin(self, method, path, query):
        if path in ("/admin/login", "/admin/login/"):
            if method == "GET":
                if self._is_admin_authenticated():
                    self._redirect("/admin")
                    return
                self._send_html(200, page_admin_login(query))
                return
            if method == "POST":
                self._handle_admin_login()
                return
            self._send_html(405, page_error(404))
            return

        if not self._is_admin_authenticated():
            self._redirect("/admin/login")
            return

        if path == "/admin/logout":
            if method != "POST":
                self._send_html(405, page_error(404))
                return
            self._redirect("/admin/login", cookies=[self._cookie(ADMIN_COOKIE_NAME, "", "/admin", 0, "Strict")])
            return

        if method == "GET" and path in ("/admin/guide", "/admin/guide/"):
            self._send_html(200, page_guide())
            return
        if method == "POST" and path == "/admin/auth":
            form = self._read_form()
            enabled = form.get("enabled", ["0"])[0] == "1"
            # 先按当前模式确认身份，再切换模式，最后用新密钥重新签发凭证。
            identity = self._admin_identity()
            portal.set_auth_vuln(enabled)
            cookies = []
            if identity:
                member = portal.get_member(identity["username"])
                if member and member.get("role") == "admin":
                    token = portal.issue_token(member, "console")
                    cookies.append(self._cookie(ADMIN_COOKIE_NAME, token, "/admin", ADMIN_SESSION_TTL, "Strict"))
            self._redirect("/admin?auth=1", cookies=cookies)
            return
        if method == "POST" and path == "/admin/portal-feature":
            form = self._read_form()
            feature_id = form.get("id", [""])[0]
            enabled = form.get("enabled", ["0"])[0] == "1"
            if feature_id in {item["id"] for item in portal.FEATURES}:
                portal.set_feature_vuln(feature_id, enabled)
                self._redirect("/admin?saved=1")
            else:
                self._redirect("/admin?error=1")
            return
        if method == "POST" and path == "/admin/toggle":
            form = self._read_form()
            module_id = form.get("id", [""])[0]
            kind = form.get("kind", ["vuln"])[0]
            enabled = form.get("enabled", ["0"])[0] == "1"
            if kind == "page":
                ok = self.manager.set_page_enabled(module_id, enabled)
            else:
                ok = self.manager.set_vuln_enabled(module_id, enabled)
            if ok:
                self._redirect("/admin?saved=1")
            else:
                self._redirect("/admin?error=1")
            return
        if method == "POST" and path == "/admin/reload":
            self.manager.reload()
            self._redirect("/admin?reloaded=1")
            return
        if method != "GET":
            self._send_html(405, page_error(404))
            return
        self._send_html(200, page_admin(query, self.manager))

    def _cookie(self, name, value, path, max_age, same_site="Lax"):
        parts = ["%s=%s" % (name, value), "Path=%s" % path, "HttpOnly", "SameSite=%s" % same_site]
        if max_age is not None:
            parts.append("Max-Age=%d" % int(max_age))
        return "; ".join(parts)

    def _read_cookie(self, name):
        raw = self.headers.get("Cookie", "")
        for part in raw.split(";"):
            key, separator, value = part.strip().partition("=")
            if separator and key == name:
                return value
        return None

    def _admin_token(self):
        return self._read_cookie(ADMIN_COOKIE_NAME)

    def _portal_token(self):
        return self._read_cookie(PORTAL_COOKIE_NAME)

    def _admin_identity(self):
        return admin_identity(self._admin_token())

    def _is_admin_authenticated(self):
        return self._admin_identity() is not None

    def _portal_user(self):
        return portal.current_user(self._portal_token(), "portal")

    def _handle_admin_login(self):
        client_ip = self.client_address[0]
        if login_is_locked(ADMIN_LOGIN_FAILURES, client_ip):
            self._redirect("/admin/login?locked=1")
            return
        form = self._read_form()
        username = form.get("username", [""])[0].strip()[:128]
        password = form.get("password", [""])[0][:512]
        if verify_admin_credentials(username, password):
            clear_login_failures(ADMIN_LOGIN_FAILURES, client_ip)
            member = portal.get_member(username) or {
                "username": username,
                "display_name": "系统管理员",
                "role": "admin",
            }
            token = portal.issue_token(member, "console")
            self._redirect(
                "/admin",
                cookies=[self._cookie(ADMIN_COOKIE_NAME, token, "/admin", ADMIN_SESSION_TTL, "Strict")],
            )
        else:
            record_login_failure(ADMIN_LOGIN_FAILURES, client_ip)
            self._redirect("/admin/login?error=1")

    def _handle_portal_login(self):
        client_ip = self.client_address[0]
        if login_is_locked(PORTAL_LOGIN_FAILURES, client_ip):
            self._redirect("/portal/login?locked=1")
            return
        form = self._read_form()
        username = form.get("username", [""])[0].strip()[:128]
        password = form.get("password", [""])[0][:512]
        existing = portal.get_member(username)
        if existing and (existing.get("status") or "active") == "disabled":
            self._redirect("/portal/login?disabled=1")
            return
        member = portal.authenticate(username, password)
        if member:
            clear_login_failures(PORTAL_LOGIN_FAILURES, client_ip)
            token = portal.issue_token(member, "portal")
            ttl = int(portal.CONFIG.get("ttl") or 7200)
            self._redirect("/portal", cookies=[self._cookie(PORTAL_COOKIE_NAME, token, "/", ttl)])
        else:
            record_login_failure(PORTAL_LOGIN_FAILURES, client_ip)
            self._redirect("/portal/login?error=1")

    def _handle_portal(self, method, path, query):
        if path in ("/portal/login", "/portal/login/"):
            if method == "GET":
                if self._portal_user():
                    self._redirect("/portal")
                    return
                self._send_html(200, portal.page_login(query))
                return
            if method == "POST":
                self._handle_portal_login()
                return
            self._send_html(405, page_error(404))
            return

        user = self._portal_user()
        if not user:
            self._redirect("/portal/login")
            return

        if path == "/portal/logout":
            if method != "POST":
                self._send_html(405, page_error(404))
                return
            self._redirect("/portal/login", cookies=[self._cookie(PORTAL_COOKIE_NAME, "", "/", 0)])
            return

        if path in ("/portal", "/portal/"):
            if method != "GET":
                self._send_html(405, page_error(404))
                return
            self._send_html(200, portal.page_dashboard(user, query))
            return

        if path in ("/portal/files", "/portal/files/"):
            if method == "GET":
                self._send_html(200, portal.page_files(user, query))
                return
            if method == "POST":
                body, content_type = self._read_body()
                _fields, files = portal.parse_multipart(body, content_type)
                upload = files.get("attachment") or {}
                _record, error = portal.save_upload(
                    user, upload.get("filename", ""), upload.get("content", b"")
                )
                self._redirect("/portal/files?error=1" if error else "/portal/files?uploaded=1")
                return
            self._send_html(405, page_error(404))
            return

        if path == "/portal/files/raw":
            if method != "GET":
                self._send_html(405, page_error(404))
                return
            record = portal.get_upload_record(query.get("name", [""])[0], user)
            data = portal.read_upload_bytes(record) if record else None
            if data is None:
                self._send_html(404, page_error(404))
                return
            disposition = "inline" if portal.feature_vuln("file_upload") else "attachment"
            self._send_bytes(
                200,
                data,
                portal.upload_content_type(record),
                {
                    "Content-Disposition": '%s; filename="%s"'
                    % (disposition, self._ascii_filename(record["stored_name"]))
                },
            )
            return

        if path in ("/portal/ticket", "/portal/ticket/"):
            if method != "GET":
                self._send_html(405, page_error(404))
                return
            page = portal.page_ticket(user, query)
            if page is None:
                self._send_html(404, page_error(404))
            else:
                self._send_html(200, page)
            return

        if path in ("/portal/admin", "/portal/admin/"):
            if user.get("role") != "admin":
                self._send_html(403, page_error(403))
                return
            if method != "GET":
                self._send_html(405, page_error(404))
                return
            self._send_html(200, portal.page_admin(user, query))
            return

        if path in ("/portal/admin/system", "/portal/admin/system/"):
            if user.get("role") != "admin":
                self._send_html(403, page_error(403))
                return
            if method != "GET":
                self._send_html(405, page_error(404))
                return
            self._send_html(200, portal.page_system(user, query))
            return

        if path == "/portal/admin/ticket":
            if user.get("role") != "admin":
                self._send_html(403, page_error(403))
                return
            if method != "POST":
                self._send_html(405, page_error(404))
                return
            form = self._read_form()
            ok = portal.update_ticket_status(form.get("id", [""])[0], form.get("status", [""])[0])
            self._redirect("/portal/admin?saved=1" if ok else "/portal/admin?error=1")
            return

        if path == "/portal/admin/member":
            if user.get("role") != "admin":
                self._send_html(403, page_error(403))
                return
            if method != "POST":
                self._send_html(405, page_error(404))
                return
            form = self._read_form()
            action = form.get("action", [""])[0]
            username = form.get("username", [""])[0]
            if action == "role":
                ok, _message = portal.admin_set_role(user["username"], username, form.get("role", [""])[0])
            elif action == "status":
                ok, _message = portal.admin_set_status(user["username"], username, form.get("status", [""])[0])
            elif action == "reset":
                temp_password, _message = portal.admin_reset_password(user["username"], username)
                ok = bool(temp_password)
                if ok:
                    portal.set_flash(
                        user["username"], "临时密码：%s（请通过安全渠道转交）" % temp_password
                    )
            else:
                ok = False
            self._redirect("/portal/admin/system?saved=1" if ok else "/portal/admin/system?error=1")
            return

        if path == "/portal/admin/settings":
            if user.get("role") != "admin":
                self._send_html(403, page_error(403))
                return
            if method != "POST":
                self._send_html(405, page_error(404))
                return
            form = self._read_form()
            portal.admin_save_settings(
                user["username"],
                form.get("announcement", [""])[0],
                form.get("enabled", ["0"])[0] == "1",
            )
            self._redirect("/portal/admin/system?saved=1")
            return

        if path == "/portal/admin/maintenance":
            if user.get("role") != "admin":
                self._send_html(403, page_error(403))
                return
            if method != "POST":
                self._send_html(405, page_error(404))
                return
            form = self._read_form()
            ok, message = portal.run_maintenance(user["username"], form.get("task", [""])[0])
            if ok:
                portal.set_flash(user["username"], message)
            self._redirect("/portal/admin/system?saved=1" if ok else "/portal/admin/system?error=1")
            return

        if path == "/portal/admin/export":
            if user.get("role") != "admin":
                self._send_html(403, page_error(403))
                return
            if method != "GET":
                self._send_html(405, page_error(404))
                return
            csv_text = portal.export_members_csv(user["username"])
            filename = "members-%s.csv" % time.strftime("%Y%m%d")
            self._send_bytes(
                200,
                csv_text.encode("utf-8"),
                "text/csv; charset=utf-8",
                {"Content-Disposition": 'attachment; filename="%s"' % filename},
            )
            return

        self._send_html(404, page_error(404))

    def _ascii_filename(self, name):
        return str(name).encode("ascii", "replace").decode("ascii").replace('"', "")

    def _read_body(self):
        """返回 (原始字节, Content-Type)。附件上传需要原始字节。"""
        try:
            length = int(self.headers.get("Content-Length", "0") or "0")
        except ValueError:
            length = 0
        if length <= 0 or length > 8_000_000:
            return b"", self.headers.get("Content-Type", "")
        return self.rfile.read(length), self.headers.get("Content-Type", "")

    def _read_form(self):
        body, _content_type = self._read_body()
        if not body:
            return {}
        return parse_qs(body.decode("utf-8", "replace"), keep_blank_values=True)

    def _handle_contact(self):
        form = self._read_form()
        if not form:
            self._redirect("/contact?error=1")
            return

        def field(name):
            return form.get(name, [""])[0].strip()

        name = field("name")
        phone = field("phone")
        email = field("email")
        if not name or (not phone and not email):
            self._redirect("/contact?error=1")
            return
        self._redirect("/contact?sent=1")

    def _redirect(self, location, cookies=None):
        self.send_response(303)
        self.send_header("Location", location)
        for cookie in cookies or []:
            self.send_header("Set-Cookie", cookie)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def _serve_static(self, path):
        rel = path[len("/static/"):]
        candidate = (STATIC_DIR / rel).resolve()
        static_root = STATIC_DIR.resolve()
        if static_root not in candidate.parents or not candidate.is_file():
            self._send_html(404, page_error(404))
            return
        data = candidate.read_bytes()
        ctype = mimetypes.guess_type(str(candidate))[0] or "application/octet-stream"
        if ctype.startswith("text/") or ctype in ("application/javascript", "image/svg+xml"):
            ctype += "; charset=utf-8"
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "public, max-age=3600")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(data)

    def _send_html(self, status, body):
        data = body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "strict-origin-when-cross-origin")
        self.end_headers()
        self.wfile.write(data)

    def _send_bytes(self, status, data, content_type, extra_headers=None):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        for key, value in (extra_headers or {}).items():
            self.send_header(key, value)
        self.end_headers()
        self.wfile.write(data)


class SiteServer(ThreadingHTTPServer):
    daemon_threads = True
    # Windows 下允许重复绑定同一端口，主动关闭以避免重复启动服务。
    allow_reuse_address = os.name != "nt"

    def handle_error(self, request, client_address):
        error = sys.exc_info()[1]
        if isinstance(error, (ConnectionResetError, BrokenPipeError)):
            return
        super().handle_error(request, client_address)


def port_is_open(host, port):
    try:
        with socket.create_connection((host, port), timeout=0.5):
            return True
    except OSError:
        return False


def existing_site_is_running(host, port):
    """端口已被占用时，判断占用者是不是本靶场。"""
    if not port_is_open(host, port):
        return False
    try:
        url = "http://%s:%d/" % (host, port)
        with urllib.request.urlopen(url, timeout=1.5) as response:
            body = response.read(4096).decode("utf-8", "ignore")
            return SITE_NAME in body
    except Exception:
        return False


def open_site_later(url):
    """给服务一点启动时间，然后打开默认浏览器。"""
    time.sleep(1.2)
    try:
        webbrowser.open(url)
    except Exception:
        pass


def main():
    host = os.environ.get("HOST", "127.0.0.1")
    port = int(os.environ.get("PORT", "8080"))
    open_browser = "--open" in [arg.lower() for arg in sys.argv[1:]]
    display_host = "127.0.0.1" if host in ("0.0.0.0", "::") else host
    site_url = "http://%s:%d" % (display_host, port)

    if port_is_open(display_host, port):
        if existing_site_is_running(display_host, port):
            print("")
            print("  泓远智联 · 本地演示站点已经在运行")
            print("  官网   : %s" % site_url)
            print("  控制台 : %s/admin" % site_url)
            if open_browser:
                try:
                    webbrowser.open(site_url)
                except Exception:
                    pass
            raise SystemExit(2)
        print("")
        print("启动失败：端口 %d 已被其他程序占用。" % port)
        print("请关闭占用该端口的程序，或设置其他端口后重试，例如：")
        print('  set PORT=8081 && python app.py --open')
        raise SystemExit(1)

    init_db()
    load_admin_credentials()
    SiteHandler.manager = ModuleManager(MODULES_DIR)

    try:
        server = SiteServer((host, port), SiteHandler)
    except OSError as exc:
        print("")
        print("启动失败：无法监听端口 %d。" % port)
        print("请关闭占用该端口的程序，或设置其他端口后重试，例如：")
        print('  set PORT=8081 && python app.py --open')
        print("错误信息：%s" % exc)
        raise SystemExit(1)

    print("")
    print("  泓远智联 · 本地演示站点已启动")
    print("  ----------------------------------------")
    print("  官网     : %s" % site_url)
    print("  控制台   : %s/admin  (仅本机)" % site_url)
    print("  ----------------------------------------")
    print("  按 Ctrl+C 停止服务")
    print("")

    if open_browser:
        threading.Thread(target=open_site_later, args=(site_url,), daemon=True).start()

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n服务已停止。")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
