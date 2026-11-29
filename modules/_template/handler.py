# -*- coding: utf-8 -*-
"""
新漏洞页面的处理程序模板。

复制整个 _template 目录为新的模块名（不要以 _ 开头），修改 module.json，
然后在此实现页面逻辑。handler 必须提供：

    handle(query, enabled) -> (html, status)

- query: parse_qs 解析后的查询参数，值为列表
- enabled: 当前模块的漏洞开关是否开启
- 返回: (完整 HTML, HTTP 状态码)
"""

import html
from pathlib import Path

from sitecore import render_page

PAGE = Path(__file__).with_name("page.html")


def handle(query, enabled):
    value = query.get("q", [""])[0]

    # 在这里根据 enabled 选择漏洞实现或安全实现。
    # 示例：关闭时对输入进行转义。
    display = value if enabled else html.escape(value)

    page = render_page(
        PAGE,
        title="示例页面",
        description="新增漏洞页面示例。",
        active="",
        body_class="page-example",
        content_value=display,
    )
    return page, 200
