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

import csv
import hashlib
import hmac
import html
import io
import json
import mimetypes
import os
import re
import secrets
import shutil
import threading
import time
from urllib.parse import quote

import jwtcore
from sitecore import BASE_DIR, DATA_DIR, DB_PATH, TEMPLATE_DIR, get_db, render_page

CONFIG_PATH = BASE_DIR / "config" / "jwt.json"
STATE_PATH = DATA_DIR / "auth.json"
SECRET_PATH = DATA_DIR / "jwt_secret.key"
PORTAL_STATE_PATH = DATA_DIR / "portal.json"
UPLOAD_DIR = DATA_DIR / "uploads"
RUNTIME_DIR = DATA_DIR / "runtime"
BACKUP_DIR = DATA_DIR / "backups"

MAX_UPLOAD_BYTES = 2 * 1024 * 1024
SAFE_UPLOAD_TYPES = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".gif": "image/gif",
    ".pdf": "application/pdf",
}

DEFAULT_CONFIG = {
    "algorithm": "HS256",
    "issuer": "horizon-portal",
    "ttl": 7200,
    "weak_secret": "hy2026",
}

TICKET_STATUSES = ("待处理", "处理中", "已解决")
ROLE_LABELS = {"admin": "管理员", "user": "普通用户"}
STATUS_LABELS = {"active": "正常", "disabled": "已禁用"}

# 门户功能：登录后才能访问，同样提供漏洞/安全两套实现。
FEATURES = [
    {
        "id": "file_upload",
        "name": "工单附件上传",
        "route": "/portal/files",
        "vuln_type": "不受限文件上传",
        "vuln_short": "UPLOAD",
        "description": "上传只限制大小，保留原始文件名与扩展名，按扩展名推断 MIME 直接返回；关闭后限制类型、随机重命名并强制下载。",
        "default_enabled": True,
    },
    {
        "id": "ticket_detail",
        "name": "工单详情",
        "route": "/portal/ticket",
        "vuln_type": "越权访问（IDOR）",
        "vuln_short": "IDOR",
        "description": "详情页只按 id 查询工单，不校验归属；关闭后强制附加当前成员条件，非本人工单返回 404。",
        "default_enabled": True,
    },
]

_FLASH = {}
_FLASH_LOCK = threading.Lock()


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


def _load_feature_state():
    try:
        raw = json.loads(PORTAL_STATE_PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return raw if isinstance(raw, dict) else {}


def feature_vuln(feature_id):
    """门户功能的漏洞模式开关，默认开启。"""
    state = _load_feature_state().get(feature_id)
    if isinstance(state, dict):
        return bool(state.get("vuln", True))
    if isinstance(state, bool):
        return state
    return True


def set_feature_vuln(feature_id, enabled):
    state = _load_feature_state()
    state[feature_id] = {"vuln": bool(enabled)}
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    tmp = PORTAL_STATE_PATH.with_suffix(".tmp")
    tmp.write_text(json.dumps(state, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(PORTAL_STATE_PATH)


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
    if not member or (member.get("status") or "active") == "disabled":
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
    if (member.get("status") or "active") == "disabled":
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


def get_ticket(ticket_id, member_id=None):
    """member_id 为 None 时不校验归属（漏洞模式）。"""
    try:
        ticket_id = int(str(ticket_id))
    except (TypeError, ValueError):
        return None
    sql = (
        "SELECT t.*, m.display_name, m.department, m.email, m.username "
        "FROM tickets t JOIN members m ON m.id = t.member_id WHERE t.id = ?"
    )
    params = [ticket_id]
    if member_id is not None:
        sql += " AND t.member_id = ?"
        params.append(member_id)
    conn = get_db()
    try:
        row = conn.execute(sql, params).fetchone()
    finally:
        conn.close()
    return dict(row) if row else None


# ---------------------------------------------------------------------------
# 附件上传
# ---------------------------------------------------------------------------


def parse_multipart(body, content_type):
    """极简 multipart/form-data 解析，返回 (fields, files)。"""
    fields, files = {}, {}
    match = re.search(r'boundary="?([^";]+)"?', content_type or "")
    if not match:
        return fields, files
    boundary = ("--" + match.group(1)).encode("utf-8")
    for chunk in body.split(boundary):
        chunk = chunk.strip(b"\r\n")
        if not chunk or chunk == b"--" or b"\r\n\r\n" not in chunk:
            continue
        raw_headers, data = chunk.split(b"\r\n\r\n", 1)
        headers = {}
        for line in raw_headers.decode("utf-8", "replace").split("\r\n"):
            name, separator, value = line.partition(":")
            if separator:
                headers[name.strip().lower()] = value.strip()
        disposition = headers.get("content-disposition", "")
        name_match = re.search(r'name="([^"]*)"', disposition)
        file_match = re.search(r'filename="([^"]*)"', disposition)
        field_name = name_match.group(1) if name_match else ""
        if file_match is not None:
            files[field_name] = {
                "filename": file_match.group(1),
                "content": data,
                "content_type": headers.get("content-type", "application/octet-stream"),
            }
        elif field_name:
            fields[field_name] = data.decode("utf-8", "replace")
    return fields, files


def _member_of(user):
    return get_member(user["username"]) or {}


def save_upload(user, filename, content):
    """保存附件，返回 (record, error)。"""
    if not content:
        return None, "请选择要上传的文件。"
    if len(content) > MAX_UPLOAD_BYTES:
        return None, "文件超过 2 MB 限制。"

    original = os.path.basename(str(filename).replace("\\", "/")).strip()[:120] or "upload.bin"
    vuln = feature_vuln("file_upload")
    if vuln:
        # 漏洞模式：保留原始文件名与扩展名，不做类型校验。
        stored_name = original
        content_type = mimetypes.guess_type(stored_name)[0] or "application/octet-stream"
    else:
        suffix = os.path.splitext(original)[1].lower()
        if suffix not in SAFE_UPLOAD_TYPES:
            return None, "只允许上传 PNG / JPG / GIF / PDF 文件。"
        stored_name = secrets.token_hex(8) + suffix
        content_type = SAFE_UPLOAD_TYPES[suffix]

    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    (UPLOAD_DIR / stored_name).write_bytes(content)

    member_id = int(_member_of(user).get("id") or 0)
    created_at = time.strftime("%Y-%m-%d %H:%M")
    conn = get_db()
    try:
        cursor = conn.execute(
            "INSERT INTO uploads (member_id, filename, stored_name, content_type, size, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (member_id, original, stored_name, content_type, len(content), created_at),
        )
        conn.commit()
        upload_id = cursor.lastrowid
    finally:
        conn.close()
    return {
        "id": upload_id,
        "member_id": member_id,
        "filename": original,
        "stored_name": stored_name,
        "content_type": content_type,
        "size": len(content),
        "created_at": created_at,
    }, ""


def list_uploads(member_id):
    conn = get_db()
    try:
        rows = conn.execute(
            "SELECT * FROM uploads WHERE member_id = ? ORDER BY id DESC", (member_id,)
        ).fetchall()
    finally:
        conn.close()
    return [dict(row) for row in rows]


def get_upload_record(stored_name, user):
    if not stored_name:
        return None
    conn = get_db()
    try:
        row = conn.execute(
            "SELECT * FROM uploads WHERE stored_name = ? ORDER BY id DESC LIMIT 1", (stored_name,)
        ).fetchone()
    finally:
        conn.close()
    if not row:
        return None
    record = dict(row)
    if feature_vuln("file_upload"):
        return record
    member = _member_of(user)
    if record["member_id"] != member.get("id") and user.get("role") != "admin":
        return None
    return record


def read_upload_bytes(record):
    target = UPLOAD_DIR / record["stored_name"]
    if not target.is_file():
        return None
    return target.read_bytes()


def upload_content_type(record):
    if feature_vuln("file_upload"):
        return mimetypes.guess_type(record["stored_name"])[0] or "application/octet-stream"
    return record["content_type"]


# ---------------------------------------------------------------------------
# 系统设置、审计与运维
# ---------------------------------------------------------------------------


def get_setting(key, default=""):
    try:
        conn = get_db()
        try:
            row = conn.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
        finally:
            conn.close()
    except Exception:
        return default
    return str(row["value"]) if row else default


def set_setting(key, value):
    conn = get_db()
    try:
        conn.execute(
            "INSERT OR REPLACE INTO settings (key, value, updated_at) VALUES (?, ?, ?)",
            (key, value, time.strftime("%Y-%m-%d %H:%M")),
        )
        conn.commit()
    finally:
        conn.close()


def log_action(actor, action, detail):
    conn = get_db()
    try:
        conn.execute(
            "INSERT INTO audit_logs (actor, action, detail, created_at) VALUES (?, ?, ?, ?)",
            (actor, action, str(detail)[:300], time.strftime("%Y-%m-%d %H:%M:%S")),
        )
        conn.commit()
    finally:
        conn.close()


def list_audit(limit=30):
    conn = get_db()
    try:
        rows = conn.execute(
            "SELECT * FROM audit_logs ORDER BY id DESC LIMIT ?", (int(limit),)
        ).fetchall()
    finally:
        conn.close()
    return [dict(row) for row in rows]


def count_admins():
    conn = get_db()
    try:
        return conn.execute(
            "SELECT COUNT(*) FROM members WHERE role = 'admin' AND status = 'active'"
        ).fetchone()[0]
    finally:
        conn.close()


def admin_set_role(actor, username, role):
    if role not in ("user", "admin"):
        return False, "角色参数不合法。"
    if username == actor:
        return False, "不能修改自己的角色。"
    member = get_member(username)
    if not member:
        return False, "成员不存在。"
    if member["role"] == "admin" and role != "admin" and count_admins() <= 1:
        return False, "至少需要保留一个管理员账号。"
    conn = get_db()
    try:
        conn.execute("UPDATE members SET role = ? WHERE username = ?", (role, username))
        conn.commit()
    finally:
        conn.close()
    log_action(actor, "修改角色", "%s：%s → %s" % (username, member["role"], role))
    return True, ""


def admin_set_status(actor, username, status):
    if status not in ("active", "disabled"):
        return False, "状态参数不合法。"
    if username == actor:
        return False, "不能禁用自己的账号。"
    member = get_member(username)
    if not member:
        return False, "成员不存在。"
    if status == "disabled" and member["role"] == "admin" and count_admins() <= 1:
        return False, "至少需要保留一个可用的管理员账号。"
    conn = get_db()
    try:
        conn.execute("UPDATE members SET status = ? WHERE username = ?", (status, username))
        conn.commit()
    finally:
        conn.close()
    log_action(actor, "修改状态", "%s：%s" % (username, STATUS_LABELS.get(status, status)))
    return True, ""


def admin_reset_password(actor, username):
    member = get_member(username)
    if not member:
        return None, "成员不存在。"
    temp_password = secrets.token_urlsafe(9)
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", temp_password.encode("utf-8"), salt, 120000)
    conn = get_db()
    try:
        conn.execute(
            "UPDATE members SET salt = ?, password_hash = ?, iterations = ? WHERE username = ?",
            (salt.hex(), digest.hex(), 120000, username),
        )
        conn.commit()
    finally:
        conn.close()
    log_action(actor, "重置密码", username)
    return temp_password, ""


def admin_save_settings(actor, announcement, enabled):
    text = announcement.strip()[:200] if enabled else ""
    set_setting("announcement", text)
    log_action(actor, "更新站点公告", text or "已关闭")
    return True, ""


def run_maintenance(actor, task):
    RUNTIME_DIR.mkdir(parents=True, exist_ok=True)
    if task == "cache":
        cache_dir = RUNTIME_DIR / "cache"
        removed = 0
        if cache_dir.is_dir():
            for item in cache_dir.iterdir():
                if item.is_file():
                    item.unlink()
                    removed += 1
        message = "缓存已清理，共删除 %d 个文件。" % removed
    elif task == "index":
        conn = get_db()
        try:
            news = conn.execute("SELECT COUNT(*) FROM news").fetchone()[0]
            tickets = conn.execute("SELECT COUNT(*) FROM tickets").fetchone()[0]
        finally:
            conn.close()
        (RUNTIME_DIR / "search-index.json").write_text(
            json.dumps({"news": news, "tickets": tickets, "built_at": time.strftime("%Y-%m-%d %H:%M:%S")},
                       ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        message = "检索索引已重建，共收录 %d 条资讯、%d 条工单。" % (news, tickets)
    elif task == "backup":
        BACKUP_DIR.mkdir(parents=True, exist_ok=True)
        target = BACKUP_DIR / ("site-%s.db" % time.strftime("%Y%m%d-%H%M%S"))
        shutil.copy2(str(DB_PATH), str(target))
        message = "数据库已备份到 %s。" % target.relative_to(BASE_DIR)
    else:
        return False, "未知的运维任务。"

    set_setting("last_maintenance", "%s · %s" % (time.strftime("%Y-%m-%d %H:%M"), message))
    log_action(actor, "执行运维任务", message)
    return True, message


def export_members_csv(actor=""):
    members = list_members()
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(["账号", "姓名", "单位", "邮箱", "角色", "状态", "开通时间"])
    for item in members:
        writer.writerow([
            item["username"],
            item["display_name"],
            item["department"],
            item["email"],
            ROLE_LABELS.get(item["role"], item["role"]),
            STATUS_LABELS.get(item.get("status") or "active", "正常"),
            item["created_at"],
        ])
    if actor:
        log_action(actor, "导出成员数据", "共 %d 条" % len(members))
    return "\ufeff" + buffer.getvalue()


def set_flash(username, text):
    with _FLASH_LOCK:
        _FLASH[username] = text


def pop_flash(username):
    with _FLASH_LOCK:
        return _FLASH.pop(username, "")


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
    elif query.get("disabled", ["0"])[0] == "1":
        banner = (
            '<div class="portal-banner is-error">'
            "<strong>账号已被禁用</strong>"
            "<span>请联系您的客户成功经理恢复账号。</span>"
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
        '<td><a class="file-link" href="/portal/ticket?id=%s"><code>%s</code></a></td>'
        "<td><strong>%s</strong><span class=\"data-sub\">%s</span></td>"
        "<td>%s</td>"
        "<td>%s</td>"
        "</tr>"
        % (
            html.escape(str(ticket["id"])),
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
        files_link='<a class="btn btn-outline btn-sm" href="/portal/files">工单附件</a>',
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


def _fmt_size(size):
    size = int(size or 0)
    if size < 1024:
        return "%d B" % size
    if size < 1024 * 1024:
        return "%.1f KB" % (size / 1024)
    return "%.1f MB" % (size / (1024 * 1024))


def page_files(user, query):
    member = _member_of(user)
    uploads = list_uploads(int(member.get("id") or 0))

    rows = "".join(
        "<tr>"
        '<td><a class="file-link" href="/portal/files/raw?name=%s"><strong>%s</strong></a>'
        '<span class="data-sub">%s</span></td>'
        "<td>%s</td>"
        "<td>%s</td>"
        "<td>%s</td>"
        "</tr>"
        % (
            quote(str(item["stored_name"])),
            html.escape(str(item["filename"])),
            html.escape(str(item["stored_name"])),
            html.escape(str(item["content_type"])),
            _fmt_size(item["size"]),
            html.escape(str(item["created_at"])),
        )
        for item in uploads
    ) or _empty_row(4, "还没有上传过附件")

    if query.get("uploaded", ["0"])[0] == "1":
        banner = '<div class="portal-banner is-success"><strong>上传成功</strong><span>附件已保存，可在下方列表中查看。</span></div>'
    elif query.get("error", ["0"])[0] == "1":
        banner = '<div class="portal-banner is-error"><strong>上传失败</strong><span>请确认文件类型与大小后重试。</span></div>'
    else:
        banner = ""

    return render_page(
        TEMPLATE_DIR / "portal_files.html",
        title="工单附件",
        description="上传与查看服务工单相关的现场照片、日志与文档。",
        active="",
        body_class="page-portal",
        banner=banner,
        file_rows=rows,
        file_count=len(uploads),
        max_size="2 MB",
    )


def page_ticket(user, query):
    member = _member_of(user)
    member_id = None if feature_vuln("ticket_detail") else int(member.get("id") or 0)
    ticket = get_ticket(query.get("id", [""])[0], member_id)
    if not ticket:
        return None

    return render_page(
        TEMPLATE_DIR / "portal_ticket.html",
        title="工单详情",
        description="查看工单处理进度与责任信息。",
        active="",
        body_class="page-portal",
        ticket_code=html.escape(str(ticket["code"])),
        ticket_title=html.escape(str(ticket["title"])),
        ticket_status=_status_pill(str(ticket["status"])),
        ticket_priority=_priority_pill(str(ticket["priority"])),
        ticket_category=html.escape(str(ticket["category"])),
        ticket_updated=html.escape(str(ticket["updated_at"])),
        ticket_summary=html.escape(str(ticket["summary"])),
        customer_name=html.escape(str(ticket["display_name"])),
        customer_username=html.escape(str(ticket["username"])),
        customer_department=html.escape(str(ticket["department"])),
        customer_email=html.escape(str(ticket["email"])),
    )


def page_system(user, query):
    members = list_members()
    audit = list_audit(30)
    announcement = get_setting("announcement", "")
    last_maintenance = get_setting("last_maintenance", "尚未执行")

    flash = pop_flash(user["username"])
    banner = ""
    if flash:
        banner = '<div class="portal-banner is-success"><strong>操作完成</strong><span>%s</span></div>' % html.escape(flash)
    elif query.get("saved", ["0"])[0] == "1":
        banner = '<div class="portal-banner is-success">设置已保存。</div>'
    elif query.get("error", ["0"])[0] == "1":
        banner = '<div class="portal-banner is-error">操作失败，请检查参数。</div>'

    member_rows = []
    for item in members:
        is_self = item["username"] == user["username"]
        status = item.get("status") or "active"
        status_pill = (
            '<span class="status-pill is-online">正常</span>'
            if status == "active"
            else '<span class="status-pill is-offline">已禁用</span>'
        )
        if is_self:
            role_cell = "%s<span class=\"data-sub\">当前账号</span>" % _role_pill(str(item["role"]))
            action_cell = '<span class="data-sub">当前登录账号不可修改</span>'
        else:
            options = "".join(
                '<option value="%s"%s>%s</option>'
                % (value, " selected" if value == item["role"] else "", html.escape(label))
                for value, label in (("user", "普通用户"), ("admin", "管理员"))
            )
            role_cell = (
                '<form class="portal-inline-form" method="post" action="/portal/admin/member">'
                '<input type="hidden" name="action" value="role">'
                '<input type="hidden" name="username" value="%s">'
                '<select name="role" aria-label="修改角色">%s</select>'
                '<button class="portal-mini-btn" type="submit">保存</button>'
                "</form>"
            ) % (html.escape(str(item["username"])), options)
            next_status = "disabled" if status == "active" else "active"
            status_label = "禁用" if status == "active" else "启用"
            action_cell = (
                '<div class="portal-action-stack">'
                '<form class="portal-inline-form" method="post" action="/portal/admin/member">'
                '<input type="hidden" name="action" value="status">'
                '<input type="hidden" name="username" value="%s">'
                '<input type="hidden" name="status" value="%s">'
                '<button class="portal-mini-btn" type="submit">%s</button>'
                "</form>"
                '<form class="portal-inline-form" method="post" action="/portal/admin/member">'
                '<input type="hidden" name="action" value="reset">'
                '<input type="hidden" name="username" value="%s">'
                '<button class="portal-mini-btn" type="submit">重置密码</button>'
                "</form>"
                "</div>"
            ) % (
                html.escape(str(item["username"])),
                next_status,
                status_label,
                html.escape(str(item["username"])),
            )

        member_rows.append(
            "<tr>"
            "<td><strong>%s</strong><span class=\"data-sub\">%s</span></td>"
            "<td>%s</td>"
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
                role_cell,
                status_pill,
                action_cell,
            )
        )

    audit_rows = "".join(
        "<tr>"
        "<td><code>%s</code></td>"
        "<td>%s</td>"
        "<td>%s</td>"
        "<td>%s</td>"
        "</tr>"
        % (
            html.escape(str(item["created_at"])),
            html.escape(str(item["actor"])),
            html.escape(str(item["action"])),
            html.escape(str(item["detail"])),
        )
        for item in audit
    ) or _empty_row(4, "暂无操作记录")

    return render_page(
        TEMPLATE_DIR / "portal_system.html",
        title="系统管理",
        description="成员账号、站点公告、运维任务与操作审计。",
        active="",
        body_class="page-portal",
        banner=banner,
        member_rows="".join(member_rows),
        member_count=len(members),
        audit_rows=audit_rows,
        audit_count=len(audit),
        announcement_value=html.escape(announcement),
        announcement_checked=" checked" if announcement else "",
        last_maintenance=html.escape(last_maintenance),
        admin_name=html.escape(user.get("display_name") or user["username"]),
    )
