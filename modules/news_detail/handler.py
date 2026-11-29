# -*- coding: utf-8 -*-
"""新闻详情：SQL 注入练习模块。"""

import html
from pathlib import Path

from sitecore import fmt_date, get_db, render_page

PAGE = Path(__file__).with_name("page.html")


def handle(query, enabled):
    news_id = query.get("id", ["1"])[0]
    conn = get_db()
    try:
        if enabled:
            # 漏洞模式：未做参数化，编号直接进入 SQL。
            sql = "SELECT id, title, category, published_at, content FROM news WHERE id = %s" % news_id
            row = conn.execute(sql).fetchone()
        else:
            # 安全模式：参数化查询。
            sql = "SELECT id, title, category, published_at, content FROM news WHERE id = ?"
            row = conn.execute(sql, (news_id,)).fetchone()

        if row is None:
            return None, 404

        related = conn.execute(
            "SELECT id, title, category, published_at FROM news "
            "WHERE id != ? ORDER BY published_at DESC LIMIT 3",
            (row["id"],),
        ).fetchall()
    finally:
        conn.close()

    related_html = "".join(
        """
<a class="related-item" href="/news/detail?id=%s">
  <span class="related-meta">%s · %s</span>
  <strong>%s</strong>
  <span class="related-arrow" aria-hidden="true">→</span>
</a>"""
        % (
            item["id"],
            fmt_date(item["published_at"]),
            html.escape(str(item["category"])),
            html.escape(str(item["title"])),
        )
        for item in related
    )

    page = render_page(
        PAGE,
        title=str(row["title"]),
        description=str(row["category"]),
        active="news",
        body_class="page-article",
        article_title=html.escape(str(row["title"])),
        article_category=html.escape(str(row["category"])),
        article_date=fmt_date(row["published_at"]),
        article_content=str(row["content"]),
        related_items=related_html,
    )
    return page, 200
