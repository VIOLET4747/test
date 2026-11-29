# -*- coding: utf-8 -*-
"""站内搜索：反射型 XSS 练习模块。"""

import html
from pathlib import Path

from sitecore import get_db, render_page, search_result

PAGE = Path(__file__).with_name("page.html")


def handle(query, enabled):
    q = query.get("q", [""])[0][:2000]
    term = q.strip()
    results = []
    if term:
        like = "%" + term + "%"
        conn = get_db()
        try:
            results = conn.execute(
                "SELECT id, title, category, published_at, summary, cover FROM news "
                "WHERE title LIKE ? OR summary LIKE ? OR content LIKE ? "
                "ORDER BY published_at DESC LIMIT 20",
                (like, like, like),
            ).fetchall()
        finally:
            conn.close()

    # 漏洞模式下原样输出关键词；安全模式下统一转义。
    display_q = q if enabled else html.escape(q)

    if term:
        if results:
            results_html = "".join(search_result(row) for row in results)
            summary = '共找到 <strong>%d</strong> 条与 “%s” 相关的内容' % (len(results), display_q)
        else:
            results_html = """
<div class="empty-state">
  <p class="empty-mark">?</p>
  <h2>没有找到相关内容</h2>
  <p>试试更换关键词，或浏览下方的热门内容。</p>
</div>"""
            summary = '没有找到与 “%s” 相关的内容' % display_q
        heading = "“%s”的搜索结果" % display_q
    else:
        results_html = """
<div class="empty-state">
  <p class="empty-mark">HY</p>
  <h2>搜索泓远智联</h2>
  <p>输入关键词，查找新闻、解决方案与行业实践。</p>
</div>"""
        summary = ""
        heading = "搜索泓远智联"

    page = render_page(
        PAGE,
        title="站内搜索",
        description="搜索泓远智联的新闻、解决方案与行业洞察。",
        active="",
        body_class="page-search",
        search_heading=heading,
        search_query_value=html.escape(q, quote=True),
        result_summary=summary,
        results_html=results_html,
    )
    return page, 200
