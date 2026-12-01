#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""客户服务中心（门户）：JWT 鉴权、账号登录、工单看板与运营后台。

JWT 是跨页面的平台级能力，无法按页面模块拆分，所以单独放在本文件，
由 app.py 在 HTTP 层调用：

    issue_token()  -> 登录成功后签发 token，由 app.py 写入 Cookie
    current_user() -> 从 Cookie 中的 token 解析出当前身份
    page_*()       -> 渲染门户页面

鉴权模式由 data/auth.json 控制，可在控制台「平台鉴权」面板切换：

    弱密钥模式（默认，教学用）
        固定弱密钥 + 不校验 iss/exp/scope + 角色直接取自 token 声明
    安全模式
        每次安装随机生成的密钥 + 校验 iss/exp/scope + 角色以数据库为准
"""

import hashlib
import hmac
import html
import json
import secrets
import time

import jwtcore
from sitecore import BASE_DIR, DATA_DIR, TEMPLATE_DIR, get_db, render_page

CONFIG_PATH = BASE_DIR / "config" / "jwt.json"
STATE_PATH = DATA_DIR / "auth.json"
SECRET_PATH = DATA_DIR / "jwt_secret.key"

DEFAULT_CONFIG = {
    "algorithm": "HS256",
    "issuer": "horizon-portal",
    "ttl": 7200,
    "weak_secret": "hy2026",
}

TICKET_STATUSES = ("待处理", "处理中", "已解决")
ROLE_LABELS = {"admin": "管理员", "user": "普通用户"}


def _load_config():
    config = dict(DEFAULT_CONFIG)
    try:
        raw = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
        if isinstance(raw, dict):
            for key, value in raw.items():
                if value not in (None, ""):
                    config[key] = value
    except (OSError, ValueError):
        pass
    return config


CONFIG = _load_config()


# ---------------------------------------------------------------------------
# 密钥与鉴权模式
# ---------------------------------------------------------------------------


def weak_secret():
    """固定弱密钥：写死在配置里，字典即可命中。"""
    return str(CONFIG.get("weak_secret") or DEFAULT_CONFIG["weak_secret"])


def strong_secret():
    """安全模式使用的密钥：首次运行随机生成，保存在 data/ 下且不进仓库。"""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    if SECRET_PATH.exists():
        value = SECRET_PATH.read_text(encoding="utf-8").strip()
        if value:
            return value
    value = secrets.token_hex(32)
    SECRET_PATH.write_text(value + "\n", encoding="utf-8")
    try:
        SECRET_PATH.chmod(0o600)
    except OSError:
        pass
    return value


def auth_vuln_enabled():
    try:
        state = json.loads(STATE_PATH.read_text(encoding="utf-8"))
        return bool(state.get("vuln", True))
    except (OSError, ValueError):
        return True


def set_auth_vuln(enabled):
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    payload = {"vuln": bool(enabled), "updated_at": int(time.time())}
    tmp = STATE_PATH.with_suffix(".tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(STATE_PATH)


# ---------------------------------------------------------------------------
# token 签发与校验
# ---------------------------------------------------------------------------


def issue_token(member, scope):
    now = int(time.time())
    ttl = int(CONFIG.get("ttl") or DEFAULT_CONFIG["ttl"])
    payload = {
        "iss": CONFIG.get("issuer"),
        "sub": member.get("username") or "",
        "role": member.get("role") or "user",
        "scope": scope,
        "name": member.get("display_name") or member.get("username") or "",
        "iat": now,
        "exp": now + ttl,
        "jti": secrets.token_hex(8),
    }
    secret = weak_secret() if auth_vuln_enabled() else strong_secret()
    return jwtcore.encode(payload, secret)


def verify_token(token, scope):
    """返回身份声明；校验失败返回 None。"""
    if not token:
        return None

    if auth_vuln_enabled():
        # 漏洞模式：只验签名，且密钥固定且可猜；iss / exp / scope 一律不校验，
        # 角色直接采信 token 中的 role 声明。
        try:
            _, payload = jwtcore.decode(token, weak_secret(), verify_exp=False)
        except jwtcore.JWTError:
            return None
        username = str(payload.get("sub") or "")
        if not username:
            return None
        return {
            "username": username,
            "role": str(payload.get("role") or "user"),
            "name": payload.get("name"),
            "vuln": True,
        }

    # 安全模式：随机密钥 + 完整声明校验 + 角色以数据库为准。
    try:
        _, payload = jwtcore.decode(
            token,
            strong_secret(),
            verify_exp=True,
            issuer=CONFIG.get("issuer"),
        )
    except jwtcore.JWTError:
        return None
    username = str(payload.get("sub") or "")
    if not username or payload.get("scope") != scope:
        return None
    member = get_member(username)
    if not member:
        return None
    return {
        "username": username,
        "role": member.get("role") or "user",
        "name": member.get("display_name"),
        "vuln": False,
    }


def current_user(token, scope="portal"):
    claims = verify_token(token, scope)
    if not claims:
        return None
    member = get_member(claims["username"]) or {}
    return {
        "username": claims["username"],
        "role": claims.get("role") or "user",
        "display_name": claims.get("name") or member.get("display_name") or claims["username"],
        "email": member.get("email") or "",
        "department": member.get("department") or "",
    }


# ---------------------------------------------------------------------------
# 数据访问
# ---------------------------------------------------------------------------


def get_member(username):
    conn = get_db()
    try:
        row = conn.execute("SELECT * FROM members WHERE username = ?", (username,)).fetchone()
    finally:
        conn.close()
    return dict(row) if row else None


def authenticate(username, password):
    member = get_member(username)
    if not member:
        return None
    try:
        salt = bytes.fromhex(str(member["salt"]))
        iterations = int(member["iterations"])
        digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)
        if hmac.compare_digest(digest.hex(), str(member["password_hash"])):
            return member
    except (ValueError, TypeError):
        return None
    return None


def list_members():
    conn = get_db()
    try:
        rows = conn.execute("SELECT * FROM members ORDER BY id").fetchall()
    finally:
        conn.close()
    return [dict(row) for row in rows]


def list_tickets(member_id=None):
    sql = (
        "SELECT t.*, m.display_name, m.department FROM tickets t "
        "JOIN members m ON m.id = t.member_id "
    )
    params = ()
    if member_id is None:
        sql += "ORDER BY t.updated_at DESC, t.id DESC"
    else:
        sql += "WHERE t.member_id = ? ORDER BY t.updated_at DESC, t.id DESC"
        params = (member_id,)
    conn = get_db()
    try:
        rows = conn.execute(sql, params).fetchall()
    finally:
        conn.close()
    return [dict(row) for row in rows]


def list_assets(member_id):
    conn = get_db()
    try:
        rows = conn.execute(
            "SELECT * FROM assets WHERE member_id = ? ORDER BY id", (member_id,)
        ).fetchall()
    finally:
        conn.close()
    return [dict(row) for row in rows]


def update_ticket_status(ticket_id, status):
    if status not in TICKET_STATUSES:
        return False
    try:
        ticket_id = int(str(ticket_id))
    except (TypeError, ValueError):
        return False
    conn = get_db()
    try:
        cursor = conn.execute(
            "UPDATE tickets SET status = ?, updated_at = ? WHERE id = ?",
            (status, time.strftime("%Y-%m-%d %H:%M"), ticket_id),
        )
        conn.commit()
        return cursor.rowcount > 0
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# 渲染辅助
# ---------------------------------------------------------------------------


def _status_pill(status):
    mapping = {"待处理": "is-pending", "处理中": "is-progress", "已解决": "is-done"}
    css = mapping.get(status, "is-pending")
    return '<span class="status-pill %s">%s</span>' % (css, html.escape(status))


def _priority_pill(priority):
    mapping = {"高": "is-high", "中": "is-mid", "低": "is-low"}
    css = mapping.get(priority, "is-low")
    return '<span class="priority-pill %s">%s</span>' % (css, html.escape(priority))


def _asset_pill(status):
    css = "is-online" if status == "在线" else "is-offline"
    return '<span class="status-pill %s">%s</span>' % (css, html.escape(status))


def _role_pill(role):
    css = "is-admin" if role == "admin" else "is-user"
    label = ROLE_LABELS.get(role, role)
    return '<span class="role-pill %s">%s</span>' % (css, html.escape(label))


def _empty_row(columns, text):
    return '<tr><td class="data-empty" colspan="%d">%s</td></tr>' % (columns, html.escape(text))


def _banner(query, success_text):
    if query.get("saved", ["0"])[0] == "1":
        return '<div class="portal-banner is-success">%s</div>' % html.escape(success_text)
    if query.get("error", ["0"])[0] == "1":
        return '<div class="portal-banner is-error">操作失败，请确认参数后重试。</div>'
    return ""


# ---------------------------------------------------------------------------
# 页面
# ---------------------------------------------------------------------------


def page_login(query):
    if query.get("locked", ["0"])[0] == "1":
        banner = (
            '<div class="portal-banner is-error">'
            "<strong>登录尝试过于频繁</strong>"
            "<span>请等待 10 分钟后再试，或重启服务清除限制。</span>"
            "</div>"
        )
    elif query.get("error", ["0"])[0] == "1":
        banner = (
            '<div class="portal-banner is-error">'
            "<strong>账号或密码不正确</strong>"
            "<span>请检查输入，连续失败 8 次将暂时锁定登录。</span>"
            "</div>"
        )
    else:
        banner = ""
    return render_page(
        TEMPLATE_DIR / "portal_login.html",
        title="客户服务中心",
        description="登录泓远智联客户服务中心，查看服务工单与设备状态。",
        active="",
        body_class="page-portal",
        login_banner=banner,
    )


def page_dashboard(user, query):
    member = get_member(user["username"]) or {}
    member_id = member.get("id")
    tickets = list_tickets(member_id) if member_id else []
    assets = list_assets(member_id) if member_id else []

    ticket_rows = "".join(
        "<tr>"
        "<td><code>%s</code></td>"
        "<td><strong>%s</strong><span class=\"data-sub\">%s</span></td>"
        "<td>%s</td>"
        "<td>%s</td>"
        "</tr>"
        % (
            html.escape(str(ticket["code"])),
            html.escape(str(ticket["title"])),
            html.escape(str(ticket["summary"])),
            _status_pill(str(ticket["status"])),
            html.escape(str(ticket["updated_at"])),
        )
        for ticket in tickets
    ) or _empty_row(4, "暂无服务工单")

    asset_rows = "".join(
        "<tr>"
        "<td><strong>%s</strong></td>"
        "<td><code>%s</code></td>"
        "<td>%s</td>"
        "<td>%s</td>"
        "</tr>"
        % (
            html.escape(str(asset["name"])),
            html.escape(str(asset["model"])),
            html.escape(str(asset["site"])),
            _asset_pill(str(asset["status"])),
        )
        for asset in assets
    ) or _empty_row(4, "暂无接入设备")

    online_count = sum(1 for asset in assets if asset["status"] == "在线")
    open_count = sum(1 for ticket in tickets if ticket["status"] != "已解决")

    admin_link = ""
    if user.get("role") == "admin":
        admin_link = '<a class="btn btn-dark btn-sm" href="/portal/admin">运营后台 <span aria-hidden="true">→</span></a>'

    return render_page(
        TEMPLATE_DIR / "portal_dashboard.html",
        title="客户服务中心",
        description="查看服务工单与已接入设备。",
        active="",
        body_class="page-portal",
        banner=_banner(query, "工单状态已更新"),
        user_name=html.escape(user.get("display_name") or user["username"]),
        user_meta="%s · %s" % (
            html.escape(user.get("department") or "未绑定单位"),
            html.escape(ROLE_LABELS.get(user.get("role"), "普通用户")),
        ),
        admin_link=admin_link,
        stat_total=len(tickets),
        stat_open=open_count,
        stat_assets=len(assets),
        stat_online=online_count,
        ticket_rows=ticket_rows,
        asset_rows=asset_rows,
        account_username=html.escape(user["username"]),
        account_dept=html.escape(user.get("department") or "—"),
        account_email=html.escape(user.get("email") or "—"),
        account_role=html.escape(ROLE_LABELS.get(user.get("role"), "普通用户")),
    )


def page_admin(user, query):
    members = list_members()
    tickets = list_tickets()

    member_rows = "".join(
        "<tr>"
        "<td><strong>%s</strong><span class=\"data-sub\">%s</span></td>"
        "<td>%s</td>"
        "<td>%s</td>"
        "<td>%s</td>"
        "<td>%s</td>"
        "</tr>"
        % (
            html.escape(str(item["display_name"])),
            html.escape(str(item["username"])),
            html.escape(str(item["department"])),
            html.escape(str(item["email"])),
            _role_pill(str(item["role"])),
            html.escape(str(item["created_at"])),
        )
        for item in members
    ) or _empty_row(5, "暂无成员")

    ticket_rows = "".join(
        "<tr>"
        "<td><code>%s</code></td>"
        "<td>%s<span class=\"data-sub\">%s</span></td>"
        "<td>%s</td>"
        "<td>%s</td>"
        "<td>%s</td>"
        "<td>%s</td>"
        "</tr>"
        % (
            html.escape(str(ticket["code"])),
            html.escape(str(ticket["display_name"])),
            html.escape(str(ticket["department"])),
            html.escape(str(ticket["title"])),
            _priority_pill(str(ticket["priority"])),
            _status_form(ticket),
            html.escape(str(ticket["updated_at"])),
        )
        for ticket in tickets
    ) or _empty_row(6, "暂无工单")

    pending = sum(1 for ticket in tickets if ticket["status"] == "待处理")
    working = sum(1 for ticket in tickets if ticket["status"] == "处理中")

    if auth_vuln_enabled():
        auth_note = (
            '<div class="portal-banner is-warn">'
            "<strong>当前为弱密钥模式</strong>"
            "<span>token 使用固定密钥签名，且不校验 scope 与有效期。运营后台的权限判断完全依赖 token 中的 role 声明。</span>"
            "</div>"
        )
    else:
        auth_note = (
            '<div class="portal-banner is-success">'
            "<strong>当前为安全模式</strong>"
            "<span>token 使用随机密钥签名，校验 iss / exp / scope，且角色以数据库为准。</span>"
            "</div>"
        )

    return render_page(
        TEMPLATE_DIR / "portal_admin.html",
        title="运营后台",
        description="客户服务中心运营后台。",
        active="",
        body_class="page-portal",
        banner=_banner(query, "工单状态已更新"),
        auth_note=auth_note,
        member_count=len(members),
        ticket_count=len(tickets),
        pending_count=pending,
        working_count=working,
        member_rows=member_rows,
        ticket_rows=ticket_rows,
        admin_name=html.escape(user.get("display_name") or user["username"]),
    )


def _status_form(ticket):
    options = "".join(
        '<option value="%s"%s>%s</option>'
        % (
            html.escape(status),
            " selected" if status == ticket["status"] else "",
            html.escape(status),
        )
        for status in TICKET_STATUSES
    )
    return (
        '<form class="portal-inline-form" method="post" action="/portal/admin/ticket">'
        '<input type="hidden" name="id" value="%s">'
        '<select name="status" aria-label="修改工单状态">%s</select>'
        '<button class="portal-mini-btn" type="submit">保存</button>'
        "</form>"
    ) % (html.escape(str(ticket["id"])), options)
