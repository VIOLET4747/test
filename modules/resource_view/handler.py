# -*- coding: utf-8 -*-
"""产品资料查阅：任意文件读取（路径穿越）练习模块。

漏洞模式：file 参数直接拼接到 downloads/ 目录，没有做路径规范化与边界校验。
安全模式：拒绝路径分隔符，解析后校验仍位于资料目录内，并限制文件类型。
"""

import html
from pathlib import Path
from urllib.parse import quote

from sitecore import BASE_DIR, render_page

PAGE = Path(__file__).with_name("page.html")
DOC_DIR = BASE_DIR / "downloads"
ALLOWED_SUFFIXES = {".txt", ".md"}
MAX_BYTES = 120_000

DOCS = [
    ("hy-edge-x5-brief.txt", "HY-Edge X5 边缘网关产品简介", "产品手册", "2026-10-12"),
    ("iiot-platform-whitepaper.txt", "工业物联网平台技术白皮书", "技术白皮书", "2026-08-30"),
    ("energy-carbon-guide.txt", "园区能源与碳管理实施指南", "实施指南", "2026-07-18"),
]


def _doc_rows():
    rows = []
    for name, title, kind, published in DOCS:
        rows.append(
            '<a class="doc-item" href="/resources/view?file=%s">'
            '<span class="doc-item-main"><strong>%s</strong><span>%s · %s</span></span>'
            '<span class="doc-item-arrow" aria-hidden="true">→</span>'
            "</a>"
            % (
                quote(name),
                html.escape(title),
                html.escape(kind),
                html.escape(published),
            )
        )
    return "".join(rows)


def _read(name, enabled):
    if enabled:
        # 漏洞模式：直接拼接，../ 不会被拦截。
        target = DOC_DIR / name
    else:
        # 安全模式：先拒绝可疑字符，再校验解析后的真实路径。
        if "/" in name or "\\" in name or ".." in name or name.startswith("."):
            raise ValueError("文件名不合法，只能填写资料目录中的文件名。")
        target = (DOC_DIR / name).resolve()
        if DOC_DIR.resolve() not in target.parents:
            raise ValueError("文件名不合法，只能填写资料目录中的文件名。")
        if target.suffix.lower() not in ALLOWED_SUFFIXES:
            raise ValueError("不支持的文件类型。")

    if not target.is_file():
        raise FileNotFoundError(name)

    raw = target.read_bytes()[:MAX_BYTES]
    return raw.decode("utf-8", "replace"), target


def handle(query, enabled):
    name = query.get("file", [""])[0].strip()[:300]
    viewer = ""
    error = ""
    if name:
        try:
            content, target = _read(name, enabled)
        except FileNotFoundError:
            return None, 404
        except (OSError, ValueError) as exc:
            error = str(exc)
        else:
            viewer = """
<div class="portal-card-head">
  <h2>%s</h2>
  <span>%s · %.1f KB</span>
</div>
<pre class="doc-viewer">%s</pre>""" % (
                html.escape(target.name),
                html.escape(target.suffix.lstrip(".").upper() or "FILE"),
                len(content.encode("utf-8")) / 1024,
                html.escape(content),
            )

    if error:
        viewer = """
<div class="portal-banner is-error">
  <strong>无法读取该文件</strong>
  <span>%s</span>
</div>""" % html.escape(error)
    elif not viewer:
        viewer = """
<div class="doc-empty">
  <p class="empty-mark">DOC</p>
  <h2>选择一份资料开始查阅</h2>
  <p>右侧资料目录中的文档均可在浏览器内直接查看，无需下载。</p>
</div>"""

    page = render_page(
        PAGE,
        title="产品资料查阅",
        description="查阅泓远智联产品手册、技术白皮书与实施指南。",
        active="",
        body_class="page-resources",
        doc_rows=_doc_rows(),
        viewer=viewer,
    )
    return page, 200
