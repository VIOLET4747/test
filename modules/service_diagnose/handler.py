# -*- coding: utf-8 -*-
"""设备连通性诊断：OS 命令注入练习模块。

漏洞模式：用户输入被直接拼接进 ping 命令，并由 shell 解释执行。
安全模式：先做白名单校验，再以参数数组调用，不经过 shell。
"""

import html
import os
import re
import subprocess
from pathlib import Path

from sitecore import render_page

PAGE = Path(__file__).with_name("page.html")

# 只允许 IP / 主机名常见字符，长度不超过 64。
HOST_PATTERN = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9.\-:]{0,62}[A-Za-z0-9])?$")
TIMEOUT = 8
MAX_OUTPUT = 4000


def _decode(raw):
    if not raw:
        return ""
    for encoding in ("utf-8", "gbk"):
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", "replace")


def _run_ping(target, vuln):
    if os.name == "nt":
        base = "ping -n 2 -w 1000"
        argv = ["ping", "-n", "2", "-w", "1000"]
    else:
        base = "ping -c 2 -W 1"
        argv = ["ping", "-c", "2", "-W", "1"]

    if vuln:
        # 漏洞模式：字符串拼接 + shell=True。
        proc = subprocess.run(base + " " + target, shell=True, capture_output=True, timeout=TIMEOUT)
    else:
        # 安全模式：参数数组，shell 不参与解析。
        proc = subprocess.run(argv + [target], shell=False, capture_output=True, timeout=TIMEOUT)

    output = _decode(proc.stdout) + _decode(proc.stderr)
    return proc.returncode, output


def _result_block(output, code):
    return """
<div class="diag-result">
  <div class="diag-result-head">
    <span>诊断输出</span>
    <span>退出码 %s</span>
  </div>
  <pre class="diag-output">%s</pre>
</div>""" % (html.escape(str(code)), html.escape(output[:MAX_OUTPUT]))


def handle(query, enabled):
    target = query.get("host", [""])[0].strip()[:200]
    result_block = ""
    if target:
        if not enabled and not HOST_PATTERN.match(target):
            result_block = """
<div class="portal-banner is-error">
  <strong>目标格式不合法</strong>
  <span>只允许 IP 地址或域名，长度不超过 64 个字符，不能包含空格与特殊符号。</span>
</div>"""
        else:
            try:
                code, output = _run_ping(target, enabled)
            except subprocess.TimeoutExpired:
                result_block = """
<div class="portal-banner is-error">
  <strong>诊断超时</strong>
  <span>目标在 %d 秒内没有响应，请检查现场网络或稍后重试。</span>
</div>""" % TIMEOUT
            except Exception as exc:  # 诊断工具自身异常
                result_block = """
<div class="portal-banner is-error">
  <strong>诊断未执行</strong>
  <span>%s</span>
</div>""" % html.escape(str(exc))
            else:
                result_block = _result_block(output.strip() or "目标没有返回任何响应。", code)

    page = render_page(
        PAGE,
        title="设备连通性诊断",
        description="从华东诊断节点发起 ICMP 探测，快速确认现场网关与设备的网络连通性。",
        active="contact",
        body_class="page-service",
        target_value=html.escape(target, quote=True),
        result_block=result_block,
    )
    return page, 200
