#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""env_check.py - 跨平台开发环境体检（只读、零第三方依赖）

适用：Windows 10/11、macOS、常见 Linux 发行版；Python 3.8+。

设计目标：
  1. 只读检测，不安装、不修改任何系统或项目设置；
  2. 默认隐藏机器名与用户名，不记录任何密钥、令牌、代理密码；
  3. 一份数据同时输出 JSON（给 AI / 自动化）、Markdown（给人 / 聊天）
     和自包含 HTML（浏览器查看）；
  4. 按“网页开发 / Python 开发 / AI 辅助”给出可操作的就绪结论；
  5. 全部检测项与最低版本都可在 JSON 配置里扩展。

直接运行：
    python env_check.py
    python env_check.py --no-network --profiles web,ai
    python env_check.py --help
"""

import argparse
import concurrent.futures
import ctypes
import datetime as _dt
import email.utils
import getpass
import html
import importlib.util
import ipaddress
import json
import locale
import os
import platform
import re
import shutil
import signal
import socket
import ssl
import subprocess
import sys
import threading
import time
import traceback
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple


_ACTIVE_LANG = "zh"
_MISSING_TR = set()

# Chinese source string/template -> English translation (used by --lang en).
_EN_TEXT = {
    '\n(function () {\n  var rows = Array.prototype.slice.call(document.querySelectorAll("#toolTable tbody tr"));\n  if (!rows.length) { return; }\n  var buttons = Array.prototype.slice.call(document.querySelectorAll(".filter-btn"));\n  var search = document.getElementById("toolSearch");\n  var count = document.getElementById("toolCount");\n  var current = "installed";\n  function applyFilter() {\n    var query = search ? search.value.trim().toLowerCase() : "";\n    var shown = 0;\n    rows.forEach(function (row) {\n      var state = row.getAttribute("data-state");\n      var inState = current === "all" || (current === "installed" ? state !== "missing" : state === current);\n      var inQuery = !query || row.getAttribute("data-search").indexOf(query) !== -1;\n      var visible = inState && inQuery;\n      row.hidden = !visible;\n      if (visible) { shown += 1; }\n    });\n    if (count) { count.textContent = "显示 " + shown + " / " + rows.length + " 项"; }\n  }\n  buttons.forEach(function (button) {\n    button.addEventListener("click", function () {\n      current = button.getAttribute("data-filter");\n      buttons.forEach(function (other) { other.classList.toggle("active", other === button); });\n      applyFilter();\n    });\n  });\n  if (search) { search.addEventListener("input", applyFilter); }\n  applyFilter();\n})();\n': '\n(function () {\n  var rows = Array.prototype.slice.call(document.querySelectorAll("#toolTable tbody tr"));\n  if (!rows.length) { return; }\n  var buttons = Array.prototype.slice.call(document.querySelectorAll(".filter-btn"));\n  var search = document.getElementById("toolSearch");\n  var count = document.getElementById("toolCount");\n  var current = "installed";\n  function applyFilter() {\n    var query = search ? search.value.trim().toLowerCase() : "";\n    var shown = 0;\n    rows.forEach(function (row) {\n      var state = row.getAttribute("data-state");\n      var inState = current === "all" || (current === "installed" ? state !== "missing" : state === current);\n      var inQuery = !query || row.getAttribute("data-search").indexOf(query) !== -1;\n      var visible = inState && inQuery;\n      row.hidden = !visible;\n      if (visible) { shown += 1; }\n    });\n    if (count) { count.textContent = "Showing " + shown + " / " + rows.length; }\n  }\n  buttons.forEach(function (button) {\n    button.addEventListener("click", function () {\n      current = button.getAttribute("data-filter");\n      buttons.forEach(function (other) { other.classList.toggle("active", other === button); });\n      applyFilter();\n    });\n  });\n  if (search) { search.addEventListener("input", applyFilter); }\n  applyFilter();\n})();\n',
    '\n体检完成。按回车键关闭本窗口...': '\nCheckup complete. Press Enter to close this window...',
    '\n已取消。': '\nCancelled.',
    '    标签：{0}': '    Label: {0}',
    '   环境体检  {0} {1}': '   Environment Checkup  {0} {1}',
    '  [{0}] {1} / {2}：{3}': '  [{0}] {1} / {2}: {3}',
    '  [{0}] {1}：必需项 {2}/{3} 通过': '  [{0}] {1}: required items {2}/{3} passed',
    '  {0}：{1}': '  {0}: {1}',
    ' · 但检测到 PAC 配置': ' · PAC configured',
    ' · 另配置了 PAC': ' · PAC also configured',
    ' · 已加载 CA 证书 {0} 个': ' · {0} CA certificates loaded',
    ' · 检测到 PAC 配置': ' · PAC configuration detected',
    ' 不可用': ' unavailable',
    ' 已设置 OLLAMA_HOST；本地检测仍只访问 127.0.0.1:11434。': ' OLLAMA_HOST is set; local check still only queries 127.0.0.1:11434.',
    ' 种': ' types',
    ' 等 {0} 个': ' and {0} more',
    ' 等 {0} 项': ' and {0} more items',
    '# 开发环境体检报告': '# Developer Environment Checkup Report',
    '## AI 与本地模型': '## AI & Local Models',
    '## 其他检查': '## Additional Checks',
    '## 工具清单': '## Tool Inventory',
    '## 总体结论': '## Overall Conclusion',
    '## 本机概览': '## Machine Overview',
    '## 相关已安装应用': '## Related Installed Apps',
    '## 系统提醒': '## System Notes',
    '## 网络连通性': '## Network Connectivity',
    '## 适配检查': '## Readiness Checks',
    '### Windows 开发设置': '### Windows Developer Settings',
    '### 代理与镜像': '### Proxy & Mirrors',
    '**处理建议**': '**Recommended actions**',
    '- **{0}**（{1}，{2}）：{3}': '- **{0}** ({1}, {2}): {3}',
    '- **{0}**：{1}': '- **{0}**: {1}',
    '- Ollama：CLI {0}；本地服务 {1}；模型 {2} 个。': '- Ollama: CLI {0}; local service {1}; {2} model(s).',
    '- PATH：{0} 个条目，重复 {1} 个，不存在的目录 {2} 个。': '- PATH: {0} entries, {1} duplicates, {2} missing directories.',
    '- WSL 已检测到；发行版：{0}。': '- WSL detected; distros: {0}.',
    '- WSL 未安装或组件未启用。': '- WSL is not installed or its component is disabled.',
    '- Windows 系统代理：已启用（{0}）': '- Windows system proxy: enabled ({0})',
    '- Windows 系统代理：未启用': '- Windows system proxy: disabled',
    '- Windows 系统代理：未读取或配置状态未知': '- Windows system proxy: state not read / unknown',
    '- core.autocrlf：{0}；init.defaultBranch：{1}。': '- core.autocrlf: {0}; init.defaultBranch: {1}.',
    '- user.name：{0}；user.email：{1}。': '- user.name: {0}; user.email: {1}.',
    '- {0}。': '- {0}.',
    '- 代理环境变量：{0}': '- Proxy env vars: {0}',
    '- 代理环境变量：未检测到。': '- Proxy env vars: none detected.',
    '- 共检查 {0} 个常见变量名。{1}': '- Checked {0} common variable names. {1}',
    '- 包管理镜像环境变量：未检测到。': '- Package mirror env vars: none detected.',
    '- 已下载模型：{0}': '- Downloaded models: {0}',
    '- 已配置的 AI API Key 环境变量：{0}': '- Configured AI API Key env vars: {0}',
    '- 已配置的 AI API Key 环境变量：未检测到。': '- Configured AI API Key env vars: none detected.',
    '- 常见 SSH 密钥：{0}（{1} 种）。': '- Common SSH keys: {0} ({1} type(s)).',
    '- 当前激活的虚拟环境：venv {0}，Conda {1}。': '- Active virtual environments: venv {0}, Conda {1}.',
    '- 模块：{0}。': '- Modules: {0}.',
    '- 版本：{0} {1}；OpenSSL：{2}。': '- Version: {0} {1}; OpenSSL: {2}.',
    '- 说明：{0}': '- Note: {0}',
    '--label 最多 60 个字符': '--label must be at most 60 characters',
    '<button type="button" class="filter-btn active" data-filter="installed">已安装 {0}</button>': '<button type="button" class="filter-btn active" data-filter="installed">Installed {0}</button>',
    '<button type="button" class="filter-btn" data-filter="all">全部 {0}</button>': '<button type="button" class="filter-btn" data-filter="all">All {0}</button>',
    '<button type="button" class="filter-btn" data-filter="missing">未安装 {0}</button>': '<button type="button" class="filter-btn" data-filter="missing">Not installed {0}</button>',
    '<button type="button" class="filter-btn" data-filter="outdated">版本提醒 {0}</button>': '<button type="button" class="filter-btn" data-filter="outdated">Outdated {0}</button>',
    '<details class="more"><summary>可选建议与一般提示（{0} 项）</summary>': '<details class="more"><summary>Optional suggestions & general notes ({0} items)</summary>',
    '<div class="empty-ok">必需项全部满足，没有需要处理的问题；下方还有可选建议与提示。</div>': '<div class="empty-ok">All required items are satisfied; no blocking issues. Optional suggestions are listed below.</div>',
    '<div class="empty-ok">没有发现需要处理的事项，当前环境可以直接开始工作。</div>': '<div class="empty-ok">Nothing needs attention; this environment is ready to work.</div>',
    '<div class="filters" role="group" aria-label="按安装状态筛选">': '<div class="filters" role="group" aria-label="Filter tools by installation status">',
    '<div class="notice">Windows 系统代理：<strong>已启用</strong> · {0}': '<div class="notice">Windows system proxy: <strong>enabled</strong> · {0}',
    '<div class="notice">Windows 系统代理：<strong>未启用</strong>': '<div class="notice">Windows system proxy: <strong>disabled</strong>',
    '<div class="notice">Windows 系统代理：状态未读取': '<div class="notice">Windows system proxy: state not read',
    '<div class="notice">已关闭外网探测（<code>--no-network</code> 或配置项），本次没有发起外网连通性请求。本地 Ollama 查询不属于外网探测。</div>': '<div class="notice">External network probing is disabled (--no-network or config); no external connectivity requests were sent. Local Ollama checks are still performed.</div>',
    '<div class="notice">未发现匹配的已安装应用；仍可根据工具清单与 PATH 判断。</div>': '<div class="notice">No matching installed apps found; refer to the tool inventory and PATH results.</div>',
    '<div class="notice">未安装 Git，或 Git 不在 PATH 中。</div>': '<div class="notice">Git is not installed or is not on PATH.</div>',
    '<div class="notice">未检测到常见 AI API Key 环境变量。如果通过桌面客户端或 CLI 的订阅账号登录，请在该工具内手动确认可用。</div>': '<div class="notice">No common AI API Key env vars detected. If you sign in via a desktop app or CLI subscription, please confirm availability in that tool.</div>',
    '<div class="notice">没有配置网络探测目标。</div>': '<div class="notice">No network probe targets configured.</div>',
    '<div class="pill-row">{0}{1}<span class="pill">模型 {2} 个</span></div>': '<div class="pill-row">{0}{1}<span class="pill">{2} model(s)</span></div>',
    '<div class="profile-head"><span class="kicker">适配方向</span>': '<div class="profile-head"><span class="kicker">Profile</span>',
    '<div class="profile-score"><strong>{0}</strong><span>/ {1} 项必需检查通过</span></div>': '<div class="profile-score"><strong>{0}</strong><span>/ {1} required checks passed</span></div>',
    '<div class="resource"><div class="row"><strong>{0}磁盘</strong><span>可用 {1} / {2} · 已用 {3}%</span></div><div class="{4}"><span style="width:{5}%"></span></div></div>': '<div class="resource"><div class="row"><strong>{0} disk</strong><span>{1} free / {2} · {3}% used</span></div><div class="{4}"><span style="width:{5}%"></span></div></div>',
    '<div class="resource"><div class="row"><strong>内存</strong><span>可用 {0} / 共 {1} · 已用 {2}%</span></div><div class="{3}"><span style="width:{4}%"></span></div></div>': '<div class="resource"><div class="row"><strong>Memory</strong><span>{0} available / {1} total · {2}% used</span></div><div class="{3}"><span style="width:{4}%"></span></div></div>',
    '<div class="table-wrap"><table id="toolTable"><thead><tr><th>工具</th><th>分类</th><th>版本 / 状态</th><th>建议最低</th><th>位置 / 备注</th></tr></thead><tbody>': '<div class="table-wrap"><table id="toolTable"><thead><tr><th>Tool</th><th>Category</th><th>Version / Status</th><th>Min version</th><th>Location / Notes</th></tr></thead><tbody>',
    '<div class="table-wrap"><table><thead><tr><th>应用</th><th>版本</th><th>相关类别</th></tr></thead><tbody>': '<div class="table-wrap"><table><thead><tr><th>App</th><th>Version</th><th>Categories</th></tr></thead><tbody>',
    '<div class="table-wrap"><table><thead><tr><th>检查项</th><th>类型</th><th>结果</th><th>详情</th></tr></thead><tbody>': '<div class="table-wrap"><table><thead><tr><th>Check</th><th>Type</th><th>Result</th><th>Details</th></tr></thead><tbody>',
    '<div class="table-wrap"><table><thead><tr><th>目标</th><th>地址</th><th>结果</th><th class="num">HTTP</th><th class="num">延迟</th><th>说明</th></tr></thead><tbody>': '<div class="table-wrap"><table><thead><tr><th>Target</th><th>URL</th><th>Result</th><th class="num">HTTP</th><th class="num">Latency</th><th>Notes</th></tr></thead><tbody>',
    '<div class="table-wrap"><table><thead><tr><th>类型</th><th>变量</th><th>值（已脱敏）</th></tr></thead><tbody>': '<div class="table-wrap"><table><thead><tr><th>Type</th><th>Variable</th><th>Value (redacted)</th></tr></thead><tbody>',
    '<div class="table-wrap"><table><thead><tr><th>设置</th><th>当前值</th><th>状态</th><th>说明</th></tr></thead><tbody>': '<div class="table-wrap"><table><thead><tr><th>Setting</th><th>Value</th><th>Status</th><th>Notes</th></tr></thead><tbody>',
    '<div>user.name / user.email</div><div>user.name：{0} · user.email：{1}</div>': '<div>user.name / user.email</div><div>user.name: {0} · user.email: {1}</div>',
    '<div>内嵌运行库</div><div>{0}</div>': '<div>Bundled libraries</div><div>{0}</div>',
    '<div>常见 SSH 密钥</div><div>{0}</div>': '<div>Common SSH keys</div><div>{0}</div>',
    '<div>标准库模块</div><div>{0}</div>': '<div>Stdlib modules</div><div>{0}</div>',
    '<div>版本</div><div>{0} {1} · OpenSSL {2}</div>': '<div>Version</div><div>{0} {1} · OpenSSL {2}</div>',
    '<div>说明</div><div>{0}</div>': '<div>Note</div><div>{0}</div>',
    '<div>路径</div><div class="mono">{0}</div>': '<div>Path</div><div class="mono">{0}</div>',
    '<div>默认 CA</div><div>{0}</div>': '<div>Default CA</div><div>{0}</div>',
    '<h1>开发环境体检报告</h1>': '<h1>Developer Environment Checkup Report</h1>',
    '<h3>Python 运行环境（脚本解释器）</h3>': '<h3>Python Runtime (script interpreter)</h3>',
    '<h3>Windows 开发设置</h3>': '<h3>Windows Developer Settings</h3>',
    '<h3>代理</h3>': '<h3>Proxy</h3>',
    '<h3>包管理器镜像与自定义端点</h3>': '<h3>Package Mirrors & Custom Endpoints</h3>',
    '<h3>打包运行时（内嵌 Python）</h3>': '<h3>Bundled Runtime (embedded Python)</h3>',
    '<input id="toolSearch" class="search" type="search" placeholder="搜索工具名称、id 或分类…" aria-label="搜索工具">': '<input id="toolSearch" class="search" type="search" placeholder="Search tool name, id or category..." aria-label="Search tools">',
    '<p class="lead">面向网页开发、程序开发与 AI 协作的本机环境快照。只读检测，默认脱敏，结果可随报告带走。</p>': '<p class="lead">Local environment snapshot for web development, software development and AI-assisted coding. Read-only, redacted by default.</p>',
    '<p class="panel-lead">共 {0} 个候选工具，已发现 {1} 个。默认只显示已安装项，可切换筛选或搜索未安装工具。</p>': '<p class="panel-lead">{1} of {0} candidate tools found. Installed items are shown by default; switch filters or search for missing tools.</p>',
    '<p class="panel-lead">只保留名称与开发工具相关的软件，不采集完整软件清单。</p>': '<p class="panel-lead">Only software related to developer tools is listed; no full software inventory is collected.</p>',
    '<p class="panel-lead">把真正影响开工的事项放在前面；可选建议和一般提示排在最后。</p>': '<p class="panel-lead">Items that block getting started come first; optional suggestions and general notes come last.</p>',
    '<p class="panel-lead">正常 {0} 项 · HTTP 异常 {1} 项 · 连接失败 {2} 项，共 {3} 项。</p>': '<p class="panel-lead">OK {0} · HTTP errors {1} · connection failures {2}, out of {3} targets.</p>',
    '<p class="panel-lead">每项按“任一满足即可”判定；刚过最低建议版本会标出提醒。</p>': '<p class="panel-lead">Each check passes if any listed alternative is present; versions below the suggested minimum are flagged.</p>',
    '<p class="panel-lead">系统身份、硬件与当前会话事实。</p>': '<p class="panel-lead">System identity, hardware and current session facts.</p>',
    '<p class="panel-lead">脚本运行环境、Git、WSL 以及 Windows 上与开发直接相关的开关。</p>': '<p class="panel-lead">Script runtime, Git, WSL and Windows switches relevant to development.</p>',
    '<p class="panel-lead">这里只判断环境变量是否存在且非空，不读取变量值，也不验证额度与有效性；订阅登录状态无法自动验证。</p>': '<p class="panel-lead">Only checks whether env vars exist and are non-empty; values are never read, quotas/validity are not verified, and subscription sign-in status cannot be verified automatically.</p>',
    '<p class="subtle">PATH：{0} 个条目，重复 {1} 个，不存在的目录 {2} 个。当前激活 venv：{3}；Conda：{4}。</p>': '<p class="subtle">PATH: {0} entries, {1} duplicates, {2} missing directories. Active venv: {3}; Conda: {4}.</p>',
    '<p class="subtle">共检查 {0} 个常见变量名。{1}</p>': '<p class="subtle">Checked {0} common variable names. {1}</p>',
    '<p class="subtle">响应头估算的系统时间偏差约 <strong>{0} 秒</strong>（仅供参考，建议大于 120 秒时校准系统时间）；探测只发送 HEAD 或极小 Range GET，不等同于浏览器实测。</p>': '<p class="subtle">Estimated clock skew from response headers: about <strong>{0} seconds</strong> (for reference; calibrate if over 120s). Probes send HEAD or tiny Range GET requests and do not replace a browser test.</p>',
    '<p class="subtle">未检测到 HTTP_PROXY / HTTPS_PROXY / ALL_PROXY / NO_PROXY 环境变量。</p>': '<p class="subtle">HTTP_PROXY / HTTPS_PROXY / ALL_PROXY / NO_PROXY environment variables not detected.</p>',
    '<p class="subtle">未检测到 NPM_CONFIG_REGISTRY、PIP_INDEX_URL、UV_*、GOPROXY 或自定义 AI 端点等环境变量；各工具将使用自身配置或官方默认源。</p>': '<p class="subtle">No NPM_CONFIG_REGISTRY, PIP_INDEX_URL, UV_*, GOPROXY or custom AI endpoint variables detected; tools will use their own config or official defaults.</p>',
    '<p class="subtle">未检测到已安装发行版。</p>': '<p class="subtle">No installed distros detected.</p>',
    '<p class="subtle">系统时间偏差未能从响应头估算；探测只发送 HEAD 或极小 Range GET，不等同于浏览器实测。</p>': '<p class="subtle">Clock skew could not be estimated from response headers; probes send HEAD or tiny Range GET requests and do not replace a browser test.</p>',
    '<p>由 {0} {1} 在本机以只读方式生成。主动网络行为只有可关闭的连通性探测，以及对本机 127.0.0.1:11434 的 Ollama 查询。</p>': '<p>Generated locally by {0} {1} in read-only mode. Outbound network activity consists only of optional connectivity probes and a local 127.0.0.1:11434 Ollama query.</p>',
    '<p>默认隐藏主机名与用户名；API Key、令牌和代理密码不会写入报告。分享前仍建议自己先预览内容。</p>': '<p>Hostnames and usernames are hidden by default; API keys, tokens and proxy passwords are never written. Preview the report before sharing.</p>',
    '<section class="panel" id="ai"><h2>AI 与本地模型</h2>': '<section class="panel" id="ai"><h2>AI & Local Models</h2>',
    '<section class="panel" id="apps"><h2>相关已安装应用</h2>': '<section class="panel" id="apps"><h2>Related Installed Apps</h2>',
    '<section class="panel" id="attention"><h2>需要关注</h2>': '<section class="panel" id="attention"><h2>Needs Attention</h2>',
    '<section class="panel" id="checks"><h2>适配检查明细</h2>': '<section class="panel" id="checks"><h2>Readiness Details</h2>',
    '<section class="panel" id="details"><h2>系统与开发设置</h2>': '<section class="panel" id="details"><h2>System & Developer Settings</h2>',
    '<section class="panel" id="network"><h2>网络与镜像</h2>': '<section class="panel" id="network"><h2>Network & Mirrors</h2>',
    '<section class="panel" id="overview"><h2>本机概览</h2>': '<section class="panel" id="overview"><h2>Machine Overview</h2>',
    '<section class="panel" id="tools"><h2>工具清单</h2>': '<section class="panel" id="tools"><h2>Tool Inventory</h2>',
    '<section class="profile-grid" aria-label="适配方向结论">': '<section class="profile-grid" aria-label="Profile readiness summary">',
    '<span class="chip">只读 · 默认脱敏</span>': '<span class="chip">Read-only · Redacted by default</span>',
    '<span class="chip">标签 · {0}</span>': '<span class="chip">Label · {0}</span>',
    '<span class="chip">生成于 {0}</span>': '<span class="chip">Generated {0}</span>',
    '<span class="chip">耗时 {0} ms</span>': '<span class="chip">Duration {0} ms</span>',
    '<span id="toolCount" class="toolbar-count">显示 {0} / {1} 项</span>': '<span id="toolCount" class="toolbar-count">Showing {0} / {1} items</span>',
    '> 只读检测 · 默认隐藏机器名与用户名 · 不包含 API Key、令牌或代理密码': '> Read-only · hostname and username hidden by default · no API keys, tokens or proxy passwords included',
    'AI 助手客户端': 'AI assistant client',
    'AI 工具': 'AI tools',
    'AI 辅助': 'AI-assisted coding',
    'CLI 已找到': 'CLI found',
    'CLI 未找到': 'CLI not found',
    'DNS 解析失败': 'DNS resolution failed',
    'Docker Compose 插件': 'Docker Compose plugin',
    'Git 已安装，但 user.name 或 user.email 尚未配置；首次提交前请补上。': 'Git is installed, but user.name or user.email is not configured; set them before your first commit.',
    'Git 版本控制': 'Git version control',
    'Git（便于 AI 改动回滚）': 'Git (for rolling back AI changes)',
    'Google（通用）': 'Google (general)',
    'HTTP {0}（服务可达但返回错误）': 'HTTP {0} (reachable, but returned an error)',
    'JSON 配置文件；未指定时读取脚本同目录的 env_check_config.json（若存在）': 'JSON config file; reads env_check_config.json next to the script if omitted (when present)',
    'JavaScript 包管理器': 'JavaScript package manager',
    'MySQL 客户端': 'MySQL client',
    'Node.js 运行时': 'Node.js runtime',
    'Node.js（很多 AI CLI 的依赖）': 'Node.js (required by many AI CLIs)',
    'Ollama 服务在线，但还没有下载任何模型。': 'Ollama service is running, but no models have been downloaded yet.',
    'Ollama 本地服务可用（{0} 个模型）': 'Local Ollama service available ({0} models)',
    'Ollama 本地模型（可选）': 'Local Ollama models (optional)',
    'OpenSSH 客户端': 'OpenSSH client',
    'PostgreSQL 客户端': 'PostgreSQL client',
    'PowerShell 执行策略': 'PowerShell execution policy',
    'PyCharm 终端': 'PyCharm terminal',
    'PyPI 官方源': 'PyPI official index',
    'PyPI 清华镜像': 'PyPI Tsinghua mirror',
    'Python 包管理工具': 'Python package manager',
    'Python 启动器（py）': 'Python launcher (py)',
    'Python 工具': 'Python tools',
    'Python 程序': 'Python development',
    'Python 运行时（≥3.10）': 'Python runtime (>=3.10)',
    'Python 运行环境（脚本解释器）': 'Python runtime (script interpreter)',
    'Rust 编译器': 'Rust compiler',
    'Shell / 终端': 'Shell / terminal',
    'Shell 与终端': 'Shell & terminal',
    'TLS 或证书错误': 'TLS or certificate error',
    'TypeScript（全局 tsc）': 'TypeScript (global tsc)',
    'VS Code 终端': 'VS Code terminal',
    'Vite（全局）': 'Vite (global)',
    'WSL 命令存在，但未能列出已安装的发行版（可能尚未初始化）。': 'WSL command exists, but installed distros could not be listed (WSL may not be initialized).',
    'WSL 命令存在，但没有检测到已安装的发行版。': 'WSL command exists, but no installed distros were detected.',
    'WSL 未安装或组件未启用': 'WSL not installed or component disabled',
    'Windows 开发人员模式': 'Windows Developer Mode',
    'Windows 长路径支持': 'Windows long path support',
    '`{0}`（{1}）': '`{0}` ({1})',
    'extra_requirements 必须是对象，且最多 20 个适配方向': 'extra_requirements must be an object with at most 20 profiles',
    'extra_requirements 的键不是合法方向名：{0}': 'extra_requirements key is not a valid profile name: {0}',
    'extra_requirements.{0} 必须是数组，且最多 50 项': 'extra_requirements.{0} must be an array with at most 50 items',
    'extra_tools 必须是数组，且最多 80 项': 'extra_tools must be an array with at most 80 items',
    'formats 只能是 json、md、html 的组合': 'formats must be a combination of json, md, html',
    'lang 只能是 zh 或 en': 'lang must be zh or en',
    'minimum_versions 引用了未知工具：{0}': 'minimum_versions references unknown tool: {0}',
    'minimum_versions 必须是对象（工具 id -> 版本号）': 'minimum_versions must be an object (tool id -> version string)',
    'minimum_versions 的键必须是工具 id，值必须是类似 1.2.3 的版本号': 'minimum_versions keys must be tool ids and values must be version strings like 1.2.3',
    'network_targets 必须是数组，且最多 20 项': 'network_targets must be an array with at most 20 items',
    'network_targets[{0}] 只能包含 label 和 url 两个字符串字段': 'network_targets[{0}] may only contain string fields label and url',
    'network_targets[{0}] 需要合法的 http/https URL 和非空标签（≤40 字符）': 'network_targets[{0}] requires a valid http/https URL and a non-empty label (<=40 chars)',
    'network_timeout 必须是 0.5 到 30 之间的秒数': 'network_timeout must be a number of seconds between 0.5 and 30',
    'npm 国内镜像': 'npm China mirror',
    'npm 官方源': 'npm official registry',
    'pnpm / yarn / bun（可选提速）': 'pnpm / yarn / bun (optional speedup)',
    'uv 安装说明：https://docs.astral.sh/uv/ 。': 'uv installation guide: https://docs.astral.sh/uv/ .',
    'uv 或 Poetry（可选）': 'uv or Poetry (optional)',
    '{0} / {1} 位': '{0} / {1}-bit',
    '{0} · {1} 逻辑核心': '{0} · {1} logical cores',
    '{0} 必须是 true 或 false': '{0} must be true or false',
    '{0} 必须是对象': '{0} must be an object',
    '{0} 必须是非空字符串数组': '{0} must be a non-empty string array',
    '{0} 有未知字段：{1}': '{0} has unknown fields: {1}',
    '{0} 至少要有一个 commands 或 paths': '{0} must specify at least one of commands or paths',
    '{0} 至少要配置 any_tools、any_apps 或 special': '{0} must specify at least one of any_tools, any_apps or special',
    '{0} 项（已隐藏）': '{0} item(s) (hidden)',
    '{0}.any_apps 引用了未知分类：{1}': '{0}.any_apps references unknown category: {1}',
    '{0}.any_tools 引用了未知工具：{1}': '{0}.any_tools references unknown tool: {1}',
    '{0}.category 必须是非空字符串': '{0}.category must be a non-empty string',
    '{0}.hint 必须是字符串': '{0}.hint must be a string',
    '{0}.id 必须形如 my_tool（小写字母、数字、下划线，2-32 位）': '{0}.id must look like my_tool (lowercase letters, digits, underscores, 2-32 chars)',
    '{0}.id 重复：{1}': '{0}.id is duplicated: {1}',
    '{0}.label 必须是非空字符串': '{0}.label must be a non-empty string',
    '{0}.min_version 必须是类似 1.2.3 的版本号': '{0}.min_version must be a version like 1.2.3',
    '{0}.name 必须是非空字符串': '{0}.name must be a non-empty string',
    '{0}.special 目前只支持 ai_access 或 python_packaging': '{0}.special currently supports only ai_access or python_packaging',
    '{0}.timeout 必须在 0.5 到 30 秒之间': '{0}.timeout must be between 0.5 and 30 seconds',
    '{0}.{1} 必须是字符串': '{0}.{1} must be a string',
    '{0}可用 {1}': '{0} available {1}',
    '{0}所在磁盘剩余空间不足 2 GB，安装依赖或构建项目可能失败。': '{0} free disk space is below 2 GB; installing dependencies or building projects may fail.',
    '{0}（低于建议 {1}）': '{0} (below suggested {1})',
    '{0}：{1}。': '{0}: {1}.',
    '{0}：可用 {1} / {2}': '{0}: {1} free / {2}',
    '| CPU | {0}（{1} 逻辑核心） |': '| CPU | {0} ({1} logical cores) |',
    '| GPU | 未检测到 NVIDIA GPU / nvidia-smi（不代表没有集成显卡） |': '| GPU | No NVIDIA GPU / nvidia-smi detected (integrated GPUs may still exist) |',
    '| Shell / 终端 | {0} / {1} |': '| Shell / terminal | {0} / {1} |',
    '| {0} | {1} {2}（{3}） |': '| {0} | {1} {2} ({3}) |',
    '| 主机名 / 用户名 | 已隐藏（使用 `--show-identity` 可显示） |': '| Hostname / username | Hidden (use `--show-identity` to show) |',
    '| 主机名 | {0} |': '| Hostname | {0} |',
    '| 内存 | {0} |': '| Memory | {0} |',
    '| 工具 | 类别 | 结果 | 最低建议 | 位置 / 备注 |': '| Tool | Category | Result | Min version | Location / Notes |',
    '| 应用 | 版本 | 相关类别 |': '| App | Version | Categories |',
    '| 操作系统 | {0} |': '| OS | {0} |',
    '| 时区 | {0} |': '| Timezone | {0} |',
    '| 权限与环境 | {0}；{1} |': '| Privileges & environment | {0}; {1} |',
    '| 检查项 | 类型 | 结果 | 详情 |': '| Check | Type | Result | Details |',
    '| 用户名 | {0} |': '| Username | {0} |',
    '| 目标 | 地址 | 结果 | HTTP | 延迟 | 说明 |': '| Target | URL | Result | HTTP | Latency | Notes |',
    '| 磁盘 | {0} |': '| Disk | {0} |',
    '| 磁盘 | 未读取 |': '| Disk | Not read |',
    '| 自定义端点变量 | 值（已脱敏） |': '| Custom endpoint variable | Value (redacted) |',
    '| 设置 | 当前值 | 状态 |': '| Setting | Value | Status |',
    '| 语言环境 | {0} · 编码 {1} |': '| Locale | {0} · encoding {1} |',
    '| 适配方向 | 结论 | 必需项通过 | 需确认 | 缺失 |': '| Profile | Status | Required passed | Need confirmation | Missing |',
    '| 镜像变量 | 值（已脱敏） |': '| Mirror variable | Value (redacted) |',
    '| 项目 | 结果 |': '| Item | Result |',
    '、': ', ',
    '不可用': 'unavailable',
    '与模型交互并让它协助项目': 'Interact with models and let them assist your project',
    '中国夏令时': 'China Daylight Time',
    '中国标准时间': 'China Standard Time',
    '主机名 / 用户名': 'Hostname / username',
    '云与部署': 'Cloud & deployment',
    '仅在使用需要符号链接或开发人员功能的工具时按需启用。': 'Enable only if you use tools that require symlinks or developer features.',
    '仅找到 Microsoft Store 执行别名，Python 尚未真正安装': 'Only a Microsoft Store execution alias was found; Python is not actually installed',
    '代码编辑器或 IDE': 'Code editor or IDE',
    '任一已选方向不是“已就绪”时以退出码 2 结束，适合 CI': "Exit with code 2 when any selected profile is not 'ready' (suitable for CI)",
    '低于建议 {0}': 'below suggested {0}',
    '例如安装 pnpm：npm install -g pnpm 。': 'Example: pnpm install via npm install -g pnpm .',
    '保存版本、回滚改动并配合 AI 编程': 'Save versions, revert changes and collaborate with AI coding',
    '共 {0} · 可用 {1}': '{0} total · {1} available',
    '其他': 'Other',
    '内存': 'Memory',
    '内存 {0}': 'Memory {0}',
    '双击无参运行时结束后也不等待回车（供启动器或自动化调用）': 'Do not wait for Enter after a bare double-click run (for launchers or automation)',
    '受限策略可能阻止 npm.ps1 等脚本；是否调整请先确认单位策略。': "A restrictive policy may block scripts like npm.ps1; check your organization's policy before changing it.",
    '只列出名称与开发工具有关的软件，不采集完整软件清单。': 'Only software whose name matches developer tools is listed; a full software list is not collected.',
    '只检查环境变量是否存在且非空；不读取、不记录变量值，也不验证额度和有效性。': 'Only checks whether environment variables exist and are non-empty; values are never read or recorded, and quotas/validity are not verified.',
    '只检测配置是否存在；不会记录 user.name、user.email 的具体内容。': 'Only checks whether configuration exists; user.name and user.email contents are never recorded.',
    '可用': 'available',
    '可用 ': 'available ',
    '可访问但报错': 'reachable with errors',
    '可选': 'optional',
    '可选建议': 'optional suggestions',
    '否': 'no',
    '在对应 Python 下执行 python -m pip --version 确认；也可安装 uv：https://docs.astral.sh/uv/ 。': 'Run python -m pip --version under that Python to confirm; or install uv: https://docs.astral.sh/uv/ .',
    '在报告中显示真实机器名和用户名（默认隐藏）': 'Show real machine name and username in reports (hidden by default)',
    '在线': 'online',
    '在终端额外列出已发现的关键工具': 'List discovered tools and optional gaps in the terminal',
    '基本就绪': 'Mostly ready',
    '失败': 'failed',
    '如安装依赖时遇到路径过长错误，可在管理员 PowerShell 中启用 LongPathsEnabled（改动前先确认单位策略）。': "For long-path errors during dependency installation, LongPathsEnabled can be enabled in an admin PowerShell (confirm your organization's policy first).",
    '存在': 'present',
    '安装 Chrome、Edge、Firefox 或 Brave 任一即可。': 'Install any of Chrome, Edge, Firefox or Brave.',
    '安装 Git：https://git-scm.com/downloads 。': 'Install Git: https://git-scm.com/downloads .',
    '安装 Node.js LTS 通常会附带 npm；需要时可再执行 npm install -g pnpm。': 'Installing Node.js LTS usually includes npm; you can also run npm install -g pnpm.',
    '安装 Node.js LTS：https://nodejs.org/ 。': 'Install Node.js LTS: https://nodejs.org/ .',
    '安装 Node.js LTS：https://nodejs.org/ 。Windows 也可执行 winget install OpenJS.NodeJS.LTS。': 'Install Node.js LTS: https://nodejs.org/ . On Windows you can also run winget install OpenJS.NodeJS.LTS.',
    '安装 Ollama：https://ollama.com/download 。': 'Install Ollama: https://ollama.com/download .',
    '安装 Python 3.10+：https://www.python.org/downloads/ 。Windows 安装时勾选 Add python.exe to PATH。': "Install Python 3.10+: https://www.python.org/downloads/ . On Windows tick 'Add python.exe to PATH'.",
    '安装与隔离第三方依赖': 'Install and isolate third-party dependencies',
    '安装任一 AI 助手 CLI 或桌面应用（如 Claude Code、Codex CLI、DSH、Cursor），也可使用浏览器中的网页版。': 'Install any AI assistant CLI or desktop app (such as Claude Code, Codex CLI, DSH, Cursor), or use a web version in your browser.',
    '安装项目依赖': 'Install project dependencies',
    '实际调用模型': 'Actually call models',
    '容器': 'container',
    '容器与虚拟化': 'Containers & virtualization',
    '就绪': 'ready',
    '已发现 **{0} / {1}** 个候选工具。': 'Found **{0} / {1}** candidate tools.',
    '已发现 AI 客户端，但登录/订阅状态无法自动验证；未检测到 API Key 环境变量或带模型的本地 Ollama': 'An AI client was found, but login/subscription status cannot be verified automatically; no API Key env var or local Ollama with models was detected',
    '已发现的工具': 'Discovered tools',
    '已启用': 'enabled',
    '已启用（未读到服务器）': 'enabled (server not read)',
    '已在默认浏览器中打开报告：{0}': 'Opened report in default browser: {0}',
    '已安装应用列表中未发现': 'Not found in installed apps list',
    '已定位程序；未执行版本探测': 'Program located; version probe skipped',
    '已就绪': 'ready',
    '已找到': 'found',
    '已找到程序，但无法执行版本探测': 'Program found, but version probe could not be executed',
    '已找到程序，但未能识别版本号': 'Program found, but version number could not be parsed',
    '已找到程序，但版本探测超时': 'Program found, but version probe timed out',
    '已找到程序，版本探测返回非零退出码': 'Program found, version probe returned a non-zero exit code',
    '已找到（版本未识别）': 'Found (version unknown)',
    '已检测到 WSL': 'WSL detected',
    '已跳过': 'skipped',
    '已通过 `--no-network` 或配置关闭外网探测，本次没有发起外网连通性请求。': 'External network probing was disabled via --no-network or config; no external connectivity requests were sent.',
    '已配置': 'configured',
    '已配置环境变量：{0}': 'Configured environment variables: {0}',
    '已隐藏（加 --show-identity 可显示）': 'hidden (pass --show-identity to show)',
    '平台不适用': 'not applicable on this platform',
    '建议把 Markdown 或 JSON 交给 AI 助手；HTML 可直接用浏览器打开。': 'Send Markdown or JSON to your AI assistant; open the HTML report directly in a browser.',
    '开发环境体检报告': 'Developer Environment Checkup Report',
    '当前以管理员/root 权限运行；体检本身只读，日常开发建议使用普通权限。': 'Currently running as administrator/root; checks are read-only, but normal privileges are recommended for daily development.',
    '当前可用内存不足 512 MB，构建项目或运行本地模型可能不稳定。': 'Available memory is below 512 MB; builds or local models may be unstable.',
    '当前平台不适用': 'Not applicable on current platform',
    '当前疑似运行在容器中；容器内的工具不代表宿主机环境。': 'Appears to be running inside a container; tools inside the container do not represent the host machine.',
    '当前目录': 'Current directory',
    '当前运行在 WSL 中；WSL 内的工具与 Windows 本机工具需要分别检查。': 'Running inside WSL; tools inside WSL and on Windows need to be checked separately.',
    '待处理（必需项）': 'Required items to resolve',
    '待补齐': 'Not ready',
    '必需': 'Required',
    '必需项 {0}/{1} 通过，需确认 {2}，缺失 {3}': 'required {0}/{1} passed, {2} need confirmation, {3} missing',
    '必需项全部满足，可直接开始工作。': 'All required items are satisfied; you can start working right away.',
    '所有外网探测均失败：可能是离线环境、DNS 解析异常，或代理/防火墙限制；请先检查网络和代理。': 'All external probes failed: possibly offline, DNS failure, or proxy/firewall restrictions; check your network and proxy first.',
    '打包运行时（内嵌 Python）': 'Bundled runtime (embedded Python)',
    '找不到配置文件：{0}': 'Config file not found: {0}',
    '找到 wsl.exe，但 WSL 组件未启用或不可用': 'Found wsl.exe, but the WSL component is disabled or unavailable',
    '报告文件': 'Report files',
    '报告生成后用默认浏览器打开 HTML 报告（需包含 html 格式）': 'Open the HTML report in the default browser after generation (requires html format)',
    '报告目录（默认：当前目录/env-check-report）': 'Report directory (default: ./env-check-report)',
    '报告默认隐藏主机名与用户名；如分享给他人或 AI，仍建议先预览内容。': 'Reports hide hostname and username by default; preview content before sharing with others or AI.',
    '探测出现异常，已跳过': 'Probe raised an unexpected error and was skipped',
    '探测只发送 HEAD 或极小 Range GET，不下载页面内容；不等同于浏览器实测。': 'Probes only send HEAD or tiny Range GET requests without downloading page bodies; they do not replace a browser test.',
    '推荐 VS Code 或 PyCharm。': 'Recommended: VS Code or PyCharm.',
    '推荐 VS Code：https://code.visualstudio.com/ 。': 'Recommended: VS Code at https://code.visualstudio.com/ .',
    '提示': 'info',
    '操作系统': 'Operating system',
    '数据库': 'Databases',
    '文件：{0} · 目录：{1}': 'File: {0} · directory: {1}',
    '无法写入报告：{0}': 'Cannot write report: {0}',
    '无法读取配置文件 {0}：{1}': 'Cannot read config file {0}: {1}',
    '日常编写与调试代码': 'Daily coding and debugging',
    '时区': 'Timezone',
    '是': 'yes',
    '普通用户': 'Standard user',
    '智谱 AI': 'Zhipu AI',
    '智谱 AI（备用名）': 'Zhipu AI (alternate name)',
    '更快的依赖安装或 monorepo 支持': 'Faster dependency installs or monorepo support',
    '更现代的环境与依赖管理': 'More modern environment and dependency management',
    '月之暗面 / Kimi': 'Moonshot / Kimi',
    '服务在线': 'Service online',
    '服务报错': 'Service error',
    '未发现匹配的已安装应用。': 'No matching installed apps found.',
    '未发现运行在 127.0.0.1:11434 的本地 Ollama 服务。': 'No local Ollama service found running on 127.0.0.1:11434.',
    '未启用或未设置': 'not enabled or not set',
    '未在 PATH 或常见安装位置找到': 'Not found in PATH or common install locations',
    '未在 PATH、常见安装位置或相关应用列表中找到': 'Not found in PATH, common install locations or related apps',
    '未在 ~/.ssh 中发现常见的 SSH 密钥；如果只用 HTTPS 访问代码仓库，可以忽略。': 'No common SSH keys found in ~/.ssh; ignore if you only access repositories over HTTPS.',
    '未安装 Git，或 Git 不在 PATH 中。': 'Git is not installed, or Git is not on PATH.',
    '未找到': 'not found',
    '未检测到': 'not detected',
    '未检测到 API Key 环境变量、带模型的本地 Ollama，也未发现 AI 客户端': 'No API Key env vars, local Ollama with models, or AI clients detected',
    '未检测到可用的 python -m pip，也未在 PATH 或常见位置找到 pip / pip3 / uv / Poetry / Conda': 'No working python -m pip detected, and no pip / pip3 / uv / Poetry / Conda found in PATH or common locations',
    '未检测到已安装发行版': 'no installed distros detected',
    '未知': 'unknown',
    '未知位置': 'unknown location',
    '未知时区': 'unknown timezone',
    '未知架构': 'unknown architecture',
    '未知系统': 'unknown OS',
    '未知适配方向：': 'Unknown profiles: ',
    '未能自动唤起浏览器，请手动打开上方 HTML 报告文件。': 'Could not open browser automatically; please open the HTML report above manually.',
    '未设置': 'not set',
    '未识别': 'not detected',
    '未读取': 'not read',
    '未配置': 'not configured',
    '本地 11434 端口有响应，但不像 Ollama 的模型列表。': 'Local port 11434 responded, but did not look like an Ollama model list.',
    '本地 Ollama 端口有响应，但状态码不是 200。': 'Local Ollama port responded, but HTTP status was not 200.',
    '本地服务未检测到': 'local service not detected',
    '本机环境（未检测到 WSL/容器标记）': 'Native environment (no WSL/container marker detected)',
    '权限 / 运行环境': 'Privileges / environment',
    '构建与编译': 'Build & compilation',
    '查看差异、提交与回滚 AI 的改动': 'View diffs, commit and roll back AI changes',
    '标签：{0}': 'Label: {0}',
    '检测到': 'detected',
    '检测到 ': 'detected ',
    '检测失败：{0}': 'Check failed: {0}',
    '模型访问方式': 'Model access',
    '正在检测环境，请稍候...': 'Checking environment, please wait...',
    '正常': 'OK',
    '正常 {0} 项，HTTP 异常 {1} 项，连接失败 {2} 项，共 {3} 项。': '{0} OK, {1} HTTP errors, {2} connection failures, out of {3} targets.',
    '没有收到 HTTP 状态码': 'No HTTP status code received',
    '没有配置网络探测目标。': 'No network probe targets configured.',
    '没有额外的系统级提醒。': 'No additional system notes.',
    '浏览器': 'Browsers',
    '火山方舟': 'Volcengine Ark',
    '版本控制': 'Version control',
    '版本未知': 'version unknown',
    '物理内存不足 8 GB；本地大模型、容器和大型前端构建可能受限。': 'Physical memory below 8 GB; local LLMs, containers and large frontend builds may be constrained.',
    '状态已启用，但未读到服务器': 'enabled, but server address not read',
    '现代浏览器': 'Modern browser',
    '生成报告失败：{0}': 'Failed to generate report: {0}',
    '生成时间：{0}': 'Generated: {0}',
    '用户目录': 'User profile',
    '由 {0} {1} 生成。检测为只读；唯一主动访问外部网络的行为是可关闭的连通性探测，另有对本机 127.0.0.1:11434 的 Ollama 查询。': 'Generated by {0} {1}. Checks are read-only; the only optional outbound activity is connectivity probing, plus local Ollama queries on 127.0.0.1:11434.',
    '硅基流动': 'SiliconFlow',
    '磁盘 未知': 'Disk unknown',
    '示例：\n  python env_check.py\n  python env_check.py --profiles web,ai --no-network\n  python env_check.py --output-dir D:\\env-reports --show-identity\n  python env_check.py --config env_check_config.json --fail-on-unready\n\n退出码：0 生成成功；2 使用了 --fail-on-unready 且至少一项未就绪；\n        3 配置错误或启动器找不到 Python；4 报告写入失败。\n        参数语法错误由 argparse 以 2 退出。': 'Examples:\n  python env_check.py\n  python env_check.py --profiles web,ai --no-network\n  python env_check.py --output-dir D:\\env-reports --show-identity\n  python env_check.py --config env_check_config.json --fail-on-unready\n  python env_check.py --lang en\n\nExit codes: 0 success; 1 unexpected runtime error; 2 --fail-on-unready failed (or argparse error);\n            3 config error / no Python found by launcher; 4 report write failure; 130 cancelled.',
    '离线或本地推理': 'Offline or local inference',
    '管理代码与回滚改动': 'Manage code and roll back changes',
    '管理员 / root': 'Administrator / root',
    '系统  {0}': 'System  {0}',
    '系统包管理器': 'System package managers',
    '系统提醒': 'System notes',
    '系统时钟与网络时间相差约 {0} 秒，可能影响 HTTPS 登录、证书校验和 API 调用。': 'System clock differs from network time by about {0} seconds, which may break HTTPS sign-in, certificate validation and API calls.',
    '系统时间偏差：未能从响应头估算。': 'Clock skew: could not be estimated from response headers.',
    '系统时间偏差：约 {0} 秒（来自响应头 Date，仅供参考）。': 'Clock skew: about {0} seconds (from response Date headers, for reference only).',
    '系统盘': 'System drive',
    '终端、Markdown 与 HTML 报告语言：zh 中文（默认）/ en English': 'Language for terminal, Markdown and HTML reports: zh Chinese (default) / en English',
    '绑定 Python {0}': 'bound to Python {0}',
    '给这份报告起个别名，例如：家里电脑 / 机房-A；不含隐私': 'Give this report an alias, e.g. lab-pc-A / home-pc; avoid private data',
    '编写、构建并调试现代网页项目': 'Write, build and debug modern web projects',
    '编写、运行并管理 Python 程序与依赖': 'Write, run and manage Python programs and dependencies',
    '编写与调试程序': 'Write and debug programs',
    '编程语言与运行时': 'Languages & runtimes',
    '编辑器': 'Editors',
    '缺失': 'missing',
    '网络  外网探测已跳过（本地 Ollama 仍检测）': 'Network  external probing skipped (local Ollama still checked)',
    '网络  未配置探测目标': 'Network  no probe targets configured',
    '网络  正常 {0} 项 · 服务报错 {1} 项 · 连接失败 {2} 项（共 {3} 项）': 'Network  {0} OK · {1} service errors · {2} connection failures (of {3})',
    '网络不可达或代理异常': 'Network unreachable or proxy error',
    '网络工具': 'Network tools',
    '网页与 Node.js': 'Web & Node.js',
    '网页前端': 'Web frontend',
    '耗时：{0} ms': 'Duration: {0} ms',
    '脚本 Python': 'Script Python',
    '自动打开浏览器失败（不影响报告文件）：{0}': 'Failed to open browser automatically (report files are unaffected): {0}',
    '自定义': 'custom',
    '自定义端点': 'custom endpoint',
    '至少选择一个适配方向（--profiles web,python,ai）': 'Select at least one profile (--profiles web,python,ai)',
    '让 AI 助手读写代码、解释项目并协助调试': 'Let an AI assistant read/write code, explain projects and help debug',
    '设置厂商 API Key 环境变量，或在 AI 工具中登录订阅账号；本地模型可安装 Ollama：https://ollama.com/download 。': 'Set a vendor API Key env var, or sign in to a subscription inside an AI tool; for local models install Ollama: https://ollama.com/download .',
    '语言 / 编码': 'Language / encoding',
    '请用 --output-dir 指定一个可写目录后重试。': 'Please specify a writable directory with --output-dir and try again.',
    '资源  CPU {0} 逻辑核心 | {1} | {2}': 'Resources  CPU {0} logical cores | {1} | {2}',
    '跨平台开发环境体检：只读采集，输出 JSON / Markdown / HTML 报告。': 'Cross-platform developer environment checkup: read-only collection, outputs JSON / Markdown / HTML reports.',
    '跳过全部外网连通性探测（本地 Ollama 检测仍会执行）': 'Skip all external connectivity probes (local Ollama checks still run)',
    '身份  {0} | {1}': 'Identity  {0} | {1}',
    '输出格式只能是 json、md、html 的组合': 'Output formats must be a combination of json, md, html',
    '输出格式，逗号分隔：json,md,html（默认全部）': 'Output formats, comma-separated: json,md,html (default: all)',
    '输出路径不是目录：{0}': 'Output path is not a directory: {0}',
    '运行前端工具链和开发服务器': 'Run frontend toolchains and dev servers',
    '运行基于 Node.js 的 AI 工具': 'Run Node.js-based AI tools',
    '运行程序和工具脚本': 'Run programs and tool scripts',
    '运行脚本的 Python 缺少 ssl 模块，HTTPS 依赖安装和部分 AI 工具可能无法使用。': 'The Python running this script lacks the ssl module; HTTPS package installs and some AI tools may not work.',
    '这是打包进 exe 的内嵌 Python 运行时，仅负责执行体检脚本，不代表系统 Python 环境（系统 Python 请看工具清单）。': 'This is the embedded Python runtime bundled inside the exe and only runs the checkup itself; it does not represent the system Python environment (see the tool inventory for system Python).',
    '这是运行脚本的 Python，不等于系统 PATH 中的开发用 Python。': 'This is the Python running the script, not necessarily the development Python on the system PATH.',
    '连接失败': 'Connection failed',
    '连接被拒绝': 'Connection refused',
    '连接被重置': 'Connection reset',
    '连接超时': 'Connection timed out',
    '连接超时（达到单目标总时限）': 'Connection timed out (per-target total budget reached)',
    '适配方向，逗号分隔：web,python,ai 或 all（默认全部内置方向）': 'Profiles, comma-separated: web,python,ai or all (default: all built-in profiles)',
    '适配结论': 'Readiness summary',
    '通用互联网': 'General internet',
    '通过 python -m pip 提供（对应解释器：{0}）': 'provided via python -m pip (interpreter: {0})',
    '配置中有未知字段：': 'Unknown fields in config: ',
    '配置处理失败：{0}': 'Config processing failed: {0}',
    '配置文件不是合法 JSON：第 {0} 行第 {1} 列，{2}': 'Config file is not valid JSON: line {0}, column {1}, {2}',
    '配置文件中的自定义检查项': 'Custom checks from config file',
    '配置文件超过 2 MB，已拒绝读取': 'Config file exceeds 2 MB; read rejected',
    '配置文件顶层必须是 JSON 对象': 'Top-level config must be a JSON object',
    '配置错误：{0}': 'Config error: {0}',
    '镜像': 'Mirror',
    '阿里云百炼 / DashScope': 'Alibaba Cloud Bailian / DashScope',
    '需注意': 'attention',
    '需确认': 'check needed',
    '需确认 {0} 项 · 缺失 {1} 项': '{0} need confirmation · {1} missing',
    '验证页面并运行浏览器开发者工具': 'Test pages and run browser developer tools',
    '默认 CA：文件 {0}；目录 {1}': 'Default CA: file {0}; directory {1}',
    '（低于建议 {0}）': ' (below suggested {0})',
    '（值已隐藏）': '(value hidden)',
    '（可用 {0}）': ' ({0} available)',
    '（可选）': ' (optional)',
    '（已用 {0}%）': ' ({0}% used)',
    '（已设置，内容已隐藏）': '(set, value hidden)',
    '（必需）': ' (required)',
    '（未内嵌打包）': ' (not bundled)',
    '（注意：独立 pip 绑定 Python {0}，与主 Python {1} 不同）': ' (note: standalone pip is bound to Python {0}, different from main Python {1})',
    '，低于建议最低版本 {0}': ', below suggested minimum {0}',
    '，缺失 {0}': ', {0} missing',
    '，需确认 {0}': ', {0} need confirmation',
    '；': '; ',
    '；但配置了 PAC': '; but PAC is configured',
    '；另配置了 PAC': '; PAC also configured',
    '；可用：': '; available: ',
    '；已加载 CA 证书 {0} 个': '; {0} CA certificates loaded',
    '；检测到 PAC 配置': '; PAC configuration detected',
}


def tr(zh: str, *args: Any, **kw: Any) -> str:
    """Translate a display template when active language is English; keep zh otherwise."""
    if _ACTIVE_LANG == "en":
        en = _EN_TEXT.get(zh)
        if en is None:
            if any('\u4e00' <= ch <= '\u9fff' for ch in zh):
                _MISSING_TR.add(zh)
            en = zh
    else:
        en = zh
    if args or kw:
        try:
            return en.format(*args, **kw)
        except (IndexError, KeyError, ValueError):
            return en
    return en


TOOL_NAME = "env-check"
TOOL_VERSION = "1.2.0"
SCHEMA_VERSION = 1

IS_WINDOWS = os.name == "nt"
IS_MAC = sys.platform == "darwin"
IS_LINUX = sys.platform.startswith("linux")
PLATFORM_ID = "windows" if IS_WINDOWS else "darwin" if IS_MAC else "linux" if IS_LINUX else sys.platform

CATEGORY_LABELS = {
    "vcs": "版本控制",
    "network": "网络工具",
    "shell": "Shell 与终端",
    "package": "系统包管理器",
    "python": "Python 工具",
    "web": "网页与 Node.js",
    "runtime": "编程语言与运行时",
    "build": "构建与编译",
    "database": "数据库",
    "container": "容器与虚拟化",
    "editor": "编辑器",
    "browser": "浏览器",
    "ai": "AI 工具",
    "cloud": "云与部署",
    "other": "其他",
}

STATUS_LABELS = {
    "ready": "已就绪",
    "attention": "基本就绪",
    "not_ready": "待补齐",
    "ok": "就绪",
    "warn": "需确认",
    "missing": "未检测到",
    "info": "提示",
    "skip": "已跳过",
    "fail": "连接失败",
}


# ---------------------------------------------------------------------------
# 已知的 AI 凭据环境变量（只检查“是否存在且非空”，绝不读取值到报告）
# ---------------------------------------------------------------------------
AI_KEY_ENV = [
    ("OpenAI", "OPENAI_API_KEY"),
    ("Anthropic", "ANTHROPIC_API_KEY"),
    ("Google Gemini", "GEMINI_API_KEY"),
    (tr('Google（通用）'), "GOOGLE_API_KEY"),
    ("DeepSeek", "DEEPSEEK_API_KEY"),
    ("OpenRouter", "OPENROUTER_API_KEY"),
    ("xAI", "XAI_API_KEY"),
    ("Groq", "GROQ_API_KEY"),
    ("Mistral", "MISTRAL_API_KEY"),
    ("Together", "TOGETHER_API_KEY"),
    ("Cohere", "COHERE_API_KEY"),
    ("Azure OpenAI", "AZURE_OPENAI_API_KEY"),
    (tr('阿里云百炼 / DashScope'), "DASHSCOPE_API_KEY"),
    (tr('月之暗面 / Kimi'), "MOONSHOT_API_KEY"),
    (tr('智谱 AI'), "ZHIPUAI_API_KEY"),
    (tr('智谱 AI（备用名）'), "ZHIPU_API_KEY"),
    (tr('硅基流动'), "SILICONFLOW_API_KEY"),
    (tr('火山方舟'), "ARK_API_KEY"),
    ("MiniMax", "MINIMAX_API_KEY"),
]

PROXY_ENV_NAMES = (
    "HTTP_PROXY",
    "HTTPS_PROXY",
    "ALL_PROXY",
    "NO_PROXY",
)

MIRROR_ENV_NAMES = (
    "NPM_CONFIG_REGISTRY",
    "YARN_REGISTRY",
    "PIP_INDEX_URL",
    "PIP_EXTRA_INDEX_URL",
    "UV_INDEX_URL",
    "UV_DEFAULT_INDEX",
    "GOPROXY",
    "GOSUMDB",
)

ENDPOINT_ENV_NAMES = (
    "OPENAI_BASE_URL",
    "OPENAI_API_BASE",
    "ANTHROPIC_BASE_URL",
    "AZURE_OPENAI_ENDPOINT",
    "OLLAMA_HOST",
)

DEFAULT_NETWORK_TARGETS = [
    {"label": tr('通用互联网'), "url": "https://example.com/"},
    {"label": tr('npm 官方源'), "url": "https://registry.npmjs.org/-/ping"},
    {"label": tr('PyPI 官方源'), "url": "https://pypi.org/simple/"},
    {"label": "GitHub", "url": "https://github.com/"},
    {"label": tr('npm 国内镜像'), "url": "https://registry.npmmirror.com/-/ping"},
    {"label": tr('PyPI 清华镜像'), "url": "https://pypi.tuna.tsinghua.edu.cn/simple/"},
]

DEFAULT_MINIMUM_VERSIONS = {
    "python": "3.10",
    "python3": "3.10",
    "py": "3.10",
    "node": "20.0",
    "npm": "9.0",
    "pnpm": "8.0",
    "yarn": "1.22",
    "bun": "1.1",
    "git": "2.30",
    "uv": "0.4",
    "pip": "23.0",
    "pip3": "23.0",
    "powershell": "5.1",
    "pwsh": "7.2",
    "docker": "20.10",
    "java": "17",
    "go": "1.20",
    "rustc": "1.70",
    "dotnet": "8.0",
}


@dataclass(frozen=True)
class ToolSpec:
    id: str
    name: str
    category: str
    commands: Tuple[str, ...] = ()
    version_args: Tuple[str, ...] = ("--version",)
    paths: Tuple[str, ...] = ()
    hint: str = ""
    min_version: Optional[str] = None
    platforms: Optional[Tuple[str, ...]] = None
    allow_execute: bool = True
    timeout: float = 5.0


def mk_tool(
    tool_id: str,
    name: str,
    category: str,
    commands: Sequence[str] = (),
    *,
    version_args: Sequence[str] = ("--version",),
    paths: Sequence[str] = (),
    hint: str = "",
    min_version: Optional[str] = None,
    platforms: Optional[Sequence[str]] = None,
    allow_execute: bool = True,
    timeout: float = 5.0,
) -> ToolSpec:
    return ToolSpec(
        id=tool_id,
        name=name,
        category=category,
        commands=tuple(commands),
        version_args=tuple(version_args),
        paths=tuple(paths),
        hint=hint,
        min_version=min_version,
        platforms=tuple(platforms) if platforms else None,
        allow_execute=allow_execute,
        timeout=timeout,
    )


# 浏览器在 Windows 上通常不进入 PATH，因此补上常见安装路径。
CHROME_PATHS = (
    "{PROGRAMFILES}/Google/Chrome/Application/chrome.exe",
    "{PROGRAMFILES_X86}/Google/Chrome/Application/chrome.exe",
    "{LOCALAPPDATA}/Google/Chrome/Application/chrome.exe",
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "{HOME}/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
)
EDGE_PATHS = (
    "{PROGRAMFILES_X86}/Microsoft/Edge/Application/msedge.exe",
    "{PROGRAMFILES}/Microsoft/Edge/Application/msedge.exe",
    "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
    "{HOME}/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
)
FIREFOX_PATHS = (
    "{PROGRAMFILES}/Mozilla Firefox/firefox.exe",
    "{PROGRAMFILES_X86}/Mozilla Firefox/firefox.exe",
    "/Applications/Firefox.app/Contents/MacOS/firefox",
    "{HOME}/Applications/Firefox.app/Contents/MacOS/firefox",
)
BRAVE_PATHS = (
    "{PROGRAMFILES}/BraveSoftware/Brave-Browser/Application/brave.exe",
    "{PROGRAMFILES_X86}/BraveSoftware/Brave-Browser/Application/brave.exe",
    "{LOCALAPPDATA}/BraveSoftware/Brave-Browser/Application/brave.exe",
    "/Applications/Brave Browser.app/Contents/MacOS/Brave Browser",
    "{HOME}/Applications/Brave Browser.app/Contents/MacOS/Brave Browser",
)
VSCODE_PATHS = (
    "{LOCALAPPDATA}/Programs/Microsoft VS Code/bin/code.cmd",
    "{PROGRAMFILES}/Microsoft VS Code/bin/code.cmd",
    "/Applications/Visual Studio Code.app/Contents/Resources/app/bin/code",
)


def build_tool_specs() -> List[ToolSpec]:
    """返回内置候选工具（新列表，每个进程只构造一次）。"""
    specs: List[ToolSpec] = [
        # 版本控制 / 网络 / Shell -------------------------------------------------
        mk_tool("git", "Git", "vcs", ("git",), min_version="2.30"),
        mk_tool("gh", "GitHub CLI", "vcs", ("gh",)),
        mk_tool("curl", "curl", "network", ("curl",)),
        mk_tool("wget", "Wget", "network", ("wget",)),
        mk_tool("ssh", tr('OpenSSH 客户端'), "network", ("ssh",), version_args=("-V",)),
        mk_tool(
            "powershell", "Windows PowerShell", "shell", ("powershell.exe", "powershell"),
            version_args=("-NoProfile", "-NonInteractive", "-Command", "$PSVersionTable.PSVersion.ToString()"),
            platforms=("windows",), timeout=6.0,
        ),
        mk_tool(
            "pwsh", "PowerShell 7+", "shell", ("pwsh", "pwsh.exe"),
            version_args=("-NoProfile", "-NonInteractive", "-Command", "$PSVersionTable.PSVersion.ToString()"),
            min_version="7.2", timeout=6.0,
        ),
        mk_tool("bash", "Bash", "shell", ("bash",)),
        mk_tool("zsh", "Zsh", "shell", ("zsh",)),
        mk_tool("fish", "Fish", "shell", ("fish",)),
        # 系统包管理器 -----------------------------------------------------------
        mk_tool("winget", "WinGet", "package", ("winget",), platforms=("windows",), timeout=7.0),
        mk_tool("choco", "Chocolatey", "package", ("choco",), platforms=("windows",)),
        mk_tool("scoop", "Scoop", "package", ("scoop",), platforms=("windows",)),
        mk_tool("brew", "Homebrew", "package", ("brew",), platforms=("darwin", "linux")),
        mk_tool("apt", "APT", "package", ("apt",), platforms=("linux",)),
        mk_tool("dnf", "DNF", "package", ("dnf",), platforms=("linux",)),
        mk_tool("yum", "YUM", "package", ("yum",), platforms=("linux",)),
        mk_tool("pacman", "pacman", "package", ("pacman",), platforms=("linux",)),
        mk_tool("zypper", "zypper", "package", ("zypper",), platforms=("linux",)),
        mk_tool("apk", "apk", "package", ("apk",), platforms=("linux",)),
        # Python ---------------------------------------------------------------
        mk_tool("python", "Python（python）", "python", ("python",), min_version="3.10"),
        mk_tool("python3", "Python（python3）", "python", ("python3",), min_version="3.10"),
        mk_tool("py", tr('Python 启动器（py）'), "python", ("py",), platforms=("windows",), min_version="3.10"),
        mk_tool("pip", "pip", "python", ("pip",), min_version="23.0"),
        mk_tool("pip3", "pip3", "python", ("pip3",), min_version="23.0"),
        mk_tool("pipx", "pipx", "python", ("pipx",)),
        mk_tool("uv", "uv", "python", ("uv",), min_version="0.4"),
        mk_tool("poetry", "Poetry", "python", ("poetry",)),
        mk_tool("conda", "Conda", "python", ("conda",)),
        # 网页 / Node.js --------------------------------------------------------
        mk_tool("node", "Node.js", "web", ("node",), min_version="20.0"),
        mk_tool("npm", "npm", "web", ("npm",), min_version="9.0"),
        mk_tool("pnpm", "pnpm", "web", ("pnpm",), min_version="8.0"),
        mk_tool("yarn", "Yarn", "web", ("yarn",), min_version="1.22"),
        mk_tool("bun", "Bun", "web", ("bun",), min_version="1.1"),
        mk_tool("corepack", "Corepack", "web", ("corepack",)),
        mk_tool("deno", "Deno", "web", ("deno",)),
        mk_tool("tsc", tr('TypeScript（全局 tsc）'), "web", ("tsc",)),
        mk_tool("vite", tr('Vite（全局）'), "web", ("vite",)),
        # 其他语言与工具链 --------------------------------------------------------
        mk_tool("java", "Java", "runtime", ("java",), version_args=("-version",), min_version="17"),
        mk_tool("javac", "javac", "runtime", ("javac",), version_args=("-version",)),
        mk_tool("mvn", "Maven", "runtime", ("mvn",), version_args=("-version",), timeout=8.0),
        mk_tool("gradle", "Gradle", "runtime", ("gradle",), version_args=("--version",), timeout=10.0),
        mk_tool("go", "Go", "runtime", ("go",), version_args=("version",), min_version="1.20"),
        mk_tool("rustc", tr('Rust 编译器'), "runtime", ("rustc",), version_args=("--version",), min_version="1.70"),
        mk_tool("cargo", "Cargo", "runtime", ("cargo",)),
        mk_tool("dotnet", ".NET SDK", "runtime", ("dotnet",), min_version="8.0"),
        mk_tool("php", "PHP", "runtime", ("php",)),
        mk_tool("composer", "Composer", "runtime", ("composer",)),
        mk_tool("ruby", "Ruby", "runtime", ("ruby",)),
        mk_tool("gcc", "GCC", "build", ("gcc",), version_args=("--version",)),
        mk_tool("g++", "G++", "build", ("g++",), version_args=("--version",)),
        mk_tool("clang", "Clang", "build", ("clang",), version_args=("--version",)),
        mk_tool("make", "Make", "build", ("make",), version_args=("--version",)),
        mk_tool("cmake", "CMake", "build", ("cmake",), version_args=("--version",)),
        mk_tool("ninja", "Ninja", "build", ("ninja",), version_args=("--version",)),
        mk_tool("sqlite3", "SQLite CLI", "database", ("sqlite3",), version_args=("--version",)),
        mk_tool("psql", tr('PostgreSQL 客户端'), "database", ("psql",), version_args=("--version",)),
        mk_tool("mysql", tr('MySQL 客户端'), "database", ("mysql",), version_args=("--version",)),
        mk_tool("redis-cli", "Redis CLI", "database", ("redis-cli",), version_args=("--version",)),
        mk_tool("mongosh", "MongoDB Shell", "database", ("mongosh",), version_args=("--version",)),
        # 容器 / 云 / 编辑器 ------------------------------------------------------
        mk_tool("docker", "Docker CLI", "container", ("docker",), min_version="20.10", timeout=6.0),
        mk_tool("docker_compose", tr('Docker Compose 插件'), "container", ("docker",), version_args=("compose", "version"), timeout=6.0),
        mk_tool("podman", "Podman", "container", ("podman",)),
        mk_tool("kubectl", "kubectl", "container", ("kubectl",), version_args=("version", "--client", "--output=yaml"), timeout=6.0),
        mk_tool("helm", "Helm", "container", ("helm",), version_args=("version", "--short")),
        mk_tool("wsl", "WSL", "container", ("wsl.exe", "wsl"), platforms=("windows",), timeout=6.0),
        mk_tool("code", "VS Code CLI", "editor", ("code", "code.cmd"), paths=VSCODE_PATHS, timeout=8.0),
        mk_tool("cursor", "Cursor", "editor", ("cursor", "cursor.cmd"), timeout=8.0),
        mk_tool("windsurf", "Windsurf", "editor", ("windsurf", "windsurf.cmd"), timeout=8.0),
        mk_tool("zed", "Zed", "editor", ("zed", "zed.exe"), timeout=8.0),
        mk_tool("azure_cli", "Azure CLI", "cloud", ("az",)),
        mk_tool("aws_cli", "AWS CLI", "cloud", ("aws",)),
        mk_tool("gcloud_cli", "Google Cloud CLI", "cloud", ("gcloud",)),
        # 浏览器（只定位文件，不执行 GUI 程序） ------------------------------------
        mk_tool("chrome", "Google Chrome", "browser", ("google-chrome", "google-chrome-stable", "chrome.exe", "chrome"), paths=CHROME_PATHS, allow_execute=False),
        mk_tool("edge", "Microsoft Edge", "browser", ("microsoft-edge", "microsoft-edge-stable", "msedge.exe", "msedge"), paths=EDGE_PATHS, allow_execute=False),
        mk_tool("firefox", "Mozilla Firefox", "browser", ("firefox", "firefox.exe"), paths=FIREFOX_PATHS, allow_execute=False),
        mk_tool("brave", "Brave", "browser", ("brave-browser", "brave", "brave.exe"), paths=BRAVE_PATHS, allow_execute=False),
        # AI 助手 / CLI ----------------------------------------------------------
        mk_tool("ollama", "Ollama", "ai", ("ollama",), timeout=6.0),
        mk_tool("claude", "Claude Code", "ai", ("claude", "claude.exe"), timeout=8.0),
        mk_tool("codex", "OpenAI Codex CLI", "ai", ("codex", "codex.cmd"), timeout=8.0),
        mk_tool("gemini", "Gemini CLI", "ai", ("gemini", "gemini.cmd"), timeout=8.0),
        mk_tool("opencode", "OpenCode", "ai", ("opencode", "opencode.exe"), timeout=8.0),
        mk_tool("aider", "Aider", "ai", ("aider",), timeout=10.0),
        mk_tool("goose", "Goose", "ai", ("goose",), timeout=8.0),
        mk_tool("crush", "Crush", "ai", ("crush",), timeout=8.0),
        mk_tool("dsh", "DeepSeek Harness CLI", "ai", ("dsh", "dsh.cmd"), timeout=8.0),
        mk_tool("qwen", "Qwen Code", "ai", ("qwen", "qwen.cmd"), timeout=8.0),
        mk_tool("copilot", "GitHub Copilot CLI", "ai", ("copilot",), timeout=8.0),
        mk_tool("cursor_agent", "Cursor Agent", "ai", ("cursor-agent", "cursor-agent.cmd"), timeout=8.0),
        mk_tool("aichat", "AIChat", "ai", ("aichat",), timeout=8.0),
        mk_tool("llm", "LLM CLI", "ai", ("llm",), timeout=8.0),
    ]
    return specs


def build_profiles(tool_specs: Sequence[ToolSpec]) -> Dict[str, Dict[str, Any]]:
    """内置的三种适配方向。requirements 中的工具只做 OR 判定。"""
    ai_cli_ids = [t.id for t in tool_specs if t.category == "ai"]
    editor_tools = ["code", "cursor", "windsurf", "zed"]
    return {
        "web": {
            "title": tr('网页前端'),
            "summary": tr('编写、构建并调试现代网页项目'),
            "requirements": [
                {
                    "label": tr('Node.js 运行时'),
                    "any_tools": ["node"],
                    "required": True,
                    "purpose": tr('运行前端工具链和开发服务器'),
                    "hint": tr('安装 Node.js LTS：https://nodejs.org/ 。Windows 也可执行 winget install OpenJS.NodeJS.LTS。'),
                },
                {
                    "label": tr('JavaScript 包管理器'),
                    "any_tools": ["npm", "pnpm", "yarn", "bun"],
                    "required": True,
                    "purpose": tr('安装项目依赖'),
                    "hint": tr('安装 Node.js LTS 通常会附带 npm；需要时可再执行 npm install -g pnpm。'),
                },
                {
                    "label": tr('现代浏览器'),
                    "any_tools": ["chrome", "edge", "firefox", "brave"],
                    "any_apps": ["browser"],
                    "required": True,
                    "purpose": tr('验证页面并运行浏览器开发者工具'),
                    "hint": tr('安装 Chrome、Edge、Firefox 或 Brave 任一即可。'),
                },
                {
                    "label": tr('Git 版本控制'),
                    "any_tools": ["git"],
                    "required": True,
                    "purpose": tr('保存版本、回滚改动并配合 AI 编程'),
                    "hint": tr('安装 Git：https://git-scm.com/downloads 。'),
                },
                {
                    "label": tr('代码编辑器或 IDE'),
                    "any_tools": editor_tools,
                    "any_apps": ["editor"],
                    "required": False,
                    "purpose": tr('日常编写与调试代码'),
                    "hint": tr('推荐 VS Code：https://code.visualstudio.com/ 。'),
                },
                {
                    "label": tr('pnpm / yarn / bun（可选提速）'),
                    "any_tools": ["pnpm", "yarn", "bun"],
                    "required": False,
                    "purpose": tr('更快的依赖安装或 monorepo 支持'),
                    "hint": tr('例如安装 pnpm：npm install -g pnpm 。'),
                },
            ],
        },
        "python": {
            "title": tr('Python 程序'),
            "summary": tr('编写、运行并管理 Python 程序与依赖'),
            "requirements": [
                {
                    "label": tr('Python 运行时（≥3.10）'),
                    "any_tools": ["python", "python3", "py"],
                    "required": True,
                    "purpose": tr('运行程序和工具脚本'),
                    "hint": tr('安装 Python 3.10+：https://www.python.org/downloads/ 。Windows 安装时勾选 Add python.exe to PATH。'),
                },
                {
                    "label": tr('Python 包管理工具'),
                    "any_tools": ["pip", "pip3", "uv", "poetry", "conda"],
                    "special": "python_packaging",
                    "required": True,
                    "purpose": tr('安装与隔离第三方依赖'),
                    "hint": tr('在对应 Python 下执行 python -m pip --version 确认；也可安装 uv：https://docs.astral.sh/uv/ 。'),
                },
                {
                    "label": tr('Git 版本控制'),
                    "any_tools": ["git"],
                    "required": True,
                    "purpose": tr('管理代码与回滚改动'),
                    "hint": tr('安装 Git：https://git-scm.com/downloads 。'),
                },
                {
                    "label": tr('代码编辑器或 IDE'),
                    "any_tools": editor_tools,
                    "any_apps": ["editor"],
                    "required": False,
                    "purpose": tr('编写与调试程序'),
                    "hint": tr('推荐 VS Code 或 PyCharm。'),
                },
                {
                    "label": tr('uv 或 Poetry（可选）'),
                    "any_tools": ["uv", "poetry"],
                    "required": False,
                    "purpose": tr('更现代的环境与依赖管理'),
                    "hint": tr('uv 安装说明：https://docs.astral.sh/uv/ 。'),
                },
            ],
        },
        "ai": {
            "title": tr('AI 辅助'),
            "summary": tr('让 AI 助手读写代码、解释项目并协助调试'),
            "requirements": [
                {
                    "label": tr('AI 助手客户端'),
                    "any_tools": ai_cli_ids,
                    "any_apps": ["ai"],
                    "auto_tools_category": "ai",
                    "required": True,
                    "purpose": tr('与模型交互并让它协助项目'),
                    "hint": tr('安装任一 AI 助手 CLI 或桌面应用（如 Claude Code、Codex CLI、DSH、Cursor），也可使用浏览器中的网页版。'),
                },
                {
                    "label": tr('模型访问方式'),
                    "special": "ai_access",
                    "required": True,
                    "purpose": tr('实际调用模型'),
                    "hint": tr('设置厂商 API Key 环境变量，或在 AI 工具中登录订阅账号；本地模型可安装 Ollama：https://ollama.com/download 。'),
                },
                {
                    "label": tr('Git（便于 AI 改动回滚）'),
                    "any_tools": ["git"],
                    "required": False,
                    "purpose": tr('查看差异、提交与回滚 AI 的改动'),
                    "hint": tr('安装 Git：https://git-scm.com/downloads 。'),
                },
                {
                    "label": tr('Node.js（很多 AI CLI 的依赖）'),
                    "any_tools": ["node"],
                    "required": False,
                    "purpose": tr('运行基于 Node.js 的 AI 工具'),
                    "hint": tr('安装 Node.js LTS：https://nodejs.org/ 。'),
                },
                {
                    "label": tr('Ollama 本地模型（可选）'),
                    "any_tools": ["ollama"],
                    "required": False,
                    "purpose": tr('离线或本地推理'),
                    "hint": tr('安装 Ollama：https://ollama.com/download 。'),
                },
            ],
        },
    }


# ---------------------------------------------------------------------------
# 已安装应用（只保留与开发相关的名称，不采集完整软件清单）
# ---------------------------------------------------------------------------
APP_CATEGORY_PATTERNS = [
    ("browser", r"google chrome|mozilla firefox|microsoft edge|brave browser|chromium|opera browser|vivaldi"),
    ("editor", r"visual studio code|^cursor\b|windsurf|^zed\b|notepad\+\+|pycharm|intellij idea|webstorm|phpstorm|goland|rider\b|clion|datagrip|sublime text|neovim|\bemacs\b|microsoft visual studio"),
    ("ai", r"ollama|lm studio|claude|chatgpt|cherry studio|chatbox|^jan(\s|$)|github copilot|windsurf|^cursor\b|continue|cline|roo code|kilo code|codex|opencode|aider|dify|anythingllm|open webui|msty|gpt4all|kobold"),
    ("container", r"docker desktop|podman desktop|rancher desktop|virtualbox|vmware workstation|hyper-v"),
    ("vcs", r"^git(\s|$)|tortoisegit|github cli"),
    ("terminal", r"windows terminal|mobaxterm|putty|tabby|wezterm|alacritty|kitty terminal"),
    ("runtime", r"node\.js|^python\s|python \d|openjdk|^java\s|^php\b|^ruby\b|microsoft \.net|\.net (runtime|sdk|host)|dotnet sdk|go programming"),
    ("database", r"mysql|postgresql|pgadmin|dbeaver|microsoft sql server|sqlite|mongodb compass|redis insight"),
    ("cloud", r"azure cli|aws command line|google cloud sdk"),
]
APP_IGNORE_PATTERN = re.compile(
    r"webview2|redistributable|language pack|hotfix|security update|^update for|"
    r"microsoft edge update|visual studio installer|build tools|python launcher|"
    r"microsoft visual c\+\+|sdk$|documentation",
    re.IGNORECASE,
)

ANSI_RE = re.compile(r"\x1b\[[0-?]*[ -/]*[@-~]")
VERSION_RE = re.compile(r"(\d+(?:\.\d+){1,3}(?:-[0-9A-Za-z.-]+)?)")
TOOL_ID_RE = re.compile(r"^[a-z][a-z0-9_]{1,31}$")


# ---------------------------------------------------------------------------
# 通用小工具：文本、版本、路径与隐私脱敏
# ---------------------------------------------------------------------------
def strip_ansi(text: str) -> str:
    return ANSI_RE.sub("", text or "")


def safe_decode(data: bytes, *, utf16: bool = False) -> str:
    if not data:
        return ""
    if utf16 or (len(data) >= 4 and data[:40].count(b"\x00") > 4):
        encodings = ("utf-16-le", "utf-16", "utf-8-sig")
    else:
        encodings = ("utf-8-sig", locale.getpreferredencoding(False) or "utf-8", "utf-8")
    for enc in encodings:
        try:
            return data.decode(enc)
        except (UnicodeDecodeError, LookupError):
            continue
    return data.decode("utf-8", "replace").replace("\x00", "")


def clean_text(value: str, limit: int = 200) -> str:
    text = strip_ansi(value or "").replace("\r", " ").replace("\n", " ").replace("\x00", "")
    text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", text)
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) > limit:
        text = text[: max(0, limit - 1)] + "…"
    return text


def shorten_path(path: Optional[str]) -> str:
    """把当前用户主目录显示为 ~，避免把用户名带进报告。"""
    if not path:
        return ""
    result = str(path)
    try:
        normalized = os.path.normpath(path)
        result = normalized
        home = os.path.normpath(os.path.expanduser("~"))
        if len(home) > 1:
            low_path = os.path.normcase(normalized)
            low_home = os.path.normcase(home)
            if low_path == low_home:
                return "~"
            prefix = low_home.rstrip("\\/") + os.sep
            if low_path.startswith(os.path.normcase(prefix)):
                result = "~" + normalized[len(home):]
    except (OSError, ValueError):
        pass
    # 兼容“工具装在另一个用户目录下”的情况，避免间接泄漏用户名。
    if IS_WINDOWS:
        result = re.sub(r"(?i)^([A-Z]:\\Users\\)[^\\]+", r"\1~", result)
    else:
        result = re.sub(r"^/(?:home|Users)/[^/]+", "~", result)
    return result


def parse_version(value: Optional[str]) -> Optional[Tuple[int, ...]]:
    if not value:
        return None
    nums = re.findall(r"\d+", str(value))
    if not nums:
        return None
    return tuple(int(n) for n in nums[:4])


def version_lt(left: str, right: str) -> bool:
    a = parse_version(left)
    b = parse_version(right)
    if a is None or b is None:
        return False
    width = max(len(a), len(b))
    return a + (0,) * (width - len(a)) < b + (0,) * (width - len(b))


def extract_version(text: str) -> Optional[str]:
    """从版本命令输出中提取第一个像版本号的内容。"""
    lines = [line for line in strip_ansi(text or "").splitlines() if line.strip()]
    for line in lines[:10]:
        match = VERSION_RE.search(line.strip())
        if match:
            return match.group(1).rstrip(".")
    return None


def _is_bare_host_port(value: str) -> bool:
    """判断无 scheme 的值是否只像 host:port / localhost / IP，避免把裸令牌回显成主机名。"""
    raw = value.strip()
    if not raw:
        return False
    if raw.lower() == "localhost":
        return True
    if raw.startswith("["):
        match = re.fullmatch(r"\[([0-9A-Fa-f:.]+)\](?::(\d{1,5}))?", raw)
        if not match:
            return False
        try:
            ipaddress.ip_address(match.group(1))
        except ValueError:
            return False
        if match.group(2) is not None and not (1 <= int(match.group(2)) <= 65535):
            return False
        return True
    if raw.count(":") == 1:
        host, port = raw.rsplit(":", 1)
        if not port.isdigit() or not (1 <= int(port) <= 65535):
            return False
    elif ":" in raw:
        # 未加方括号的 IPv6 或其它带多个冒号的值：不当作裸地址回显。
        return False
    else:
        # 没写端口时，只接受 localhost 与 IPv4；其它裸字符串可能是令牌。
        try:
            ipaddress.IPv4Address(raw)
            return True
        except ValueError:
            return raw.lower() == "localhost"
    if not host or len(host) > 253:
        return False
    if host.lower() == "localhost":
        return True
    try:
        ipaddress.ip_address(host)
        return True
    except ValueError:
        pass
    # 主机名标签：字母/数字/连字符/点；不允许控制字符和长随机片段。
    return bool(re.fullmatch(r"[A-Za-z0-9](?:[A-Za-z0-9.-]{0,251}[A-Za-z0-9])?", host)) and ".." not in host


def sanitize_url(value: str, *, keep_path: bool = False, allow_bare_host: bool = True) -> str:
    """仅保留 scheme、主机和端口；可选保留路径。绝不包含账号、查询串或片段。"""
    raw = (value or "").strip()
    if not raw:
        return ""
    if any(ch.isspace() or ord(ch) < 32 for ch in raw):
        return tr('（值已隐藏）')
    if "://" not in raw:
        if not allow_bare_host:
            return tr('（值已隐藏）')
        host_part = raw.rsplit("@", 1)[-1]
        if not _is_bare_host_port(host_part):
            return tr('（值已隐藏）')
        raw = "http://" + raw
    try:
        parts = urllib.parse.urlsplit(raw)
        if parts.scheme.lower() not in ("http", "https", "socks4", "socks4a", "socks5", "socks5h"):
            return tr('（值已隐藏）')
        host = parts.hostname or ""
        if not host or any(ch.isspace() for ch in host):
            return tr('（值已隐藏）')
        if ":" in host and not host.startswith("["):
            host = "[" + host + "]"
        try:
            port = parts.port
        except ValueError:
            port = None
        netloc = host + (f":{port}" if port else "")
        path = parts.path if keep_path else ""
        if len(path) > 72:
            path = path[:69] + "..."
        return f"{parts.scheme.lower()}://{netloc}{path}"
    except Exception:
        return tr('（值已隐藏）')


def get_env_ci(name: str) -> Tuple[Optional[str], str]:
    """Windows 环境变量不区分大小写；其他平台兼容大小写两种常见写法。"""
    if IS_WINDOWS:
        for key, value in os.environ.items():
            if key.upper() == name.upper():
                return key, value
        return None, ""
    for key in (name, name.lower()):
        if key in os.environ:
            return key, os.environ.get(key, "")
    return None, ""


def env_is_set(name: str) -> bool:
    _, value = get_env_ci(name)
    return bool(value.strip())


def short_error(exc: BaseException) -> str:
    message = clean_text(str(exc), 140)
    return f"{type(exc).__name__}: {message}" if message else type(exc).__name__


# ---------------------------------------------------------------------------
# 配置与命令行
# ---------------------------------------------------------------------------
class ConfigError(Exception):
    pass


DEFAULT_CONFIG_FILENAME = "env_check_config.json"


def _require_bool(value: Any, field: str) -> bool:
    if not isinstance(value, bool):
        raise ConfigError(tr('{0} 必须是 true 或 false', (field)))
    return value


def _require_string_list(value: Any, field: str) -> List[str]:
    if not isinstance(value, list) or any(not isinstance(item, str) or not item.strip() for item in value):
        raise ConfigError(tr('{0} 必须是非空字符串数组', (field)))
    return [item.strip() for item in value]


def read_json_config(path: Path) -> Dict[str, Any]:
    try:
        if path.stat().st_size > 2 * 1024 * 1024:
            raise ConfigError(tr('配置文件超过 2 MB，已拒绝读取'))
        with path.open("r", encoding="utf-8-sig") as handle:
            data = json.load(handle)
    except ConfigError:
        raise
    except FileNotFoundError:
        raise ConfigError(tr('找不到配置文件：{0}', (path)))
    except (OSError, UnicodeError) as exc:
        raise ConfigError(tr('无法读取配置文件 {0}：{1}', (path), (short_error(exc))))
    except json.JSONDecodeError as exc:
        raise ConfigError(tr('配置文件不是合法 JSON：第 {0} 行第 {1} 列，{2}', (exc.lineno), (exc.colno), (exc.msg)))
    if not isinstance(data, dict):
        raise ConfigError(tr('配置文件顶层必须是 JSON 对象'))
    return data


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="env_check.py",
        description=tr('跨平台开发环境体检：只读采集，输出 JSON / Markdown / HTML 报告。'),
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            tr('示例：\n  python env_check.py\n  python env_check.py --profiles web,ai --no-network\n  python env_check.py --output-dir D:\\env-reports --show-identity\n  python env_check.py --config env_check_config.json --fail-on-unready\n\n退出码：0 生成成功；2 使用了 --fail-on-unready 且至少一项未就绪；\n        3 配置错误或启动器找不到 Python；4 报告写入失败。\n        参数语法错误由 argparse 以 2 退出。')
        ),
    )
    parser.add_argument("--profiles", metavar="LIST", help=tr('适配方向，逗号分隔：web,python,ai 或 all（默认全部内置方向）'))
    parser.add_argument("--config", metavar="FILE", help=tr('JSON 配置文件；未指定时读取脚本同目录的 env_check_config.json（若存在）'))
    parser.add_argument("--no-network", action="store_true", help=tr('跳过全部外网连通性探测（本地 Ollama 检测仍会执行）'))
    parser.add_argument("--format", dest="formats", metavar="LIST", help=tr('输出格式，逗号分隔：json,md,html（默认全部）'))
    parser.add_argument("--output-dir", metavar="DIR", help=tr('报告目录（默认：当前目录/env-check-report）'))
    parser.add_argument("--label", metavar="TEXT", help=tr('给这份报告起个别名，例如：家里电脑 / 机房-A；不含隐私'))
    parser.add_argument("--show-identity", action="store_true", help=tr('在报告中显示真实机器名和用户名（默认隐藏）'))
    parser.add_argument("--fail-on-unready", action="store_true", help=tr('任一已选方向不是“已就绪”时以退出码 2 结束，适合 CI'))
    parser.add_argument("--verbose", "-v", action="store_true", help=tr('在终端额外列出已发现的关键工具'))
    parser.add_argument("--open-report", action="store_true", help=tr('报告生成后用默认浏览器打开 HTML 报告（需包含 html 格式）'))
    parser.add_argument("--no-pause", action="store_true", help=tr('双击无参运行时结束后也不等待回车（供启动器或自动化调用）'))
    parser.add_argument("--lang", choices=("zh", "en"), default=None, help=tr("终端、Markdown 与 HTML 报告语言：zh 中文（默认）/ en English"))
    parser.add_argument("--version", action="version", version=f"%(prog)s {TOOL_VERSION}")
    return parser


def apply_config(
    args: argparse.Namespace,
    specs: List[ToolSpec],
    profiles: Dict[str, Dict[str, Any]],
) -> Tuple[Dict[str, Any], List[ToolSpec], Dict[str, Dict[str, Any]]]:
    """合并 内置默认值 -> JSON 配置 -> 命令行参数。返回设置、工具、适配方向。"""
    cfg_path: Optional[Path] = None
    if args.config:
        cfg_path = Path(args.config).expanduser()
        if not cfg_path.is_file():
            raise ConfigError(tr('找不到配置文件：{0}', (cfg_path)))
    else:
        candidate = Path(__file__).resolve().parent / DEFAULT_CONFIG_FILENAME
        if candidate.is_file():
            cfg_path = candidate
    cfg = read_json_config(cfg_path) if cfg_path else {}

    allowed_top = {
        "profiles", "network", "network_timeout", "network_targets", "formats",
        "show_identity", "fail_on_unready", "minimum_versions", "extra_tools", "extra_requirements", "lang",
    }
    unknown = sorted(set(cfg) - allowed_top)
    if unknown:
        raise ConfigError(tr('配置中有未知字段：') + ", ".join(unknown))
    for key in ("network", "show_identity", "fail_on_unready"):
        if key in cfg:
            _require_bool(cfg[key], key)
    if "lang" in cfg and cfg["lang"] not in ("zh", "en"):
        raise ConfigError(tr("lang 只能是 zh 或 en"))
    if "network_timeout" in cfg:
        val = cfg["network_timeout"]
        if isinstance(val, bool) or not isinstance(val, (int, float)) or not (0.5 <= float(val) <= 30):
            raise ConfigError(tr('network_timeout 必须是 0.5 到 30 之间的秒数'))
    if "formats" in cfg:
        formats = _require_string_list(cfg["formats"], "formats")
        if not formats or any(item.lower() not in ("json", "md", "html") for item in formats):
            raise ConfigError(tr('formats 只能是 json、md、html 的组合'))
    if "profiles" in cfg:
        _require_string_list(cfg["profiles"], "profiles")

    # 扩展工具 ---------------------------------------------------------------
    extra_tools = cfg.get("extra_tools", [])
    if not isinstance(extra_tools, list) or len(extra_tools) > 80:
        raise ConfigError(tr('extra_tools 必须是数组，且最多 80 项'))
    existing_ids = {spec.id for spec in specs}
    allowed_tool = {
        "id", "name", "category", "commands", "version_args", "paths", "hint",
        "min_version", "platforms", "allow_execute", "timeout",
    }
    for index, item in enumerate(extra_tools):
        where = f"extra_tools[{index}]"
        if not isinstance(item, dict):
            raise ConfigError(tr('{0} 必须是对象', (where)))
        bad = sorted(set(item) - allowed_tool)
        if bad:
            raise ConfigError(tr('{0} 有未知字段：{1}', (where), (', '.join(bad))))
        tool_id = item.get("id")
        if not isinstance(tool_id, str) or not TOOL_ID_RE.match(tool_id):
            raise ConfigError(tr('{0}.id 必须形如 my_tool（小写字母、数字、下划线，2-32 位）', (where)))
        if tool_id in existing_ids:
            raise ConfigError(tr('{0}.id 重复：{1}', (where), (tool_id)))
        existing_ids.add(tool_id)
        name = item.get("name")
        category = item.get("category", "other")
        commands = _require_string_list(item.get("commands", []), f"{where}.commands") if "commands" in item else []
        paths = _require_string_list(item.get("paths", []), f"{where}.paths") if "paths" in item else []
        if not commands and not paths:
            raise ConfigError(tr('{0} 至少要有一个 commands 或 paths', (where)))
        if not isinstance(name, str) or not name.strip():
            raise ConfigError(tr('{0}.name 必须是非空字符串', (where)))
        if not isinstance(category, str) or not category.strip():
            raise ConfigError(tr('{0}.category 必须是非空字符串', (where)))
        version_args = _require_string_list(item.get("version_args", ["--version"]), f"{where}.version_args")
        platforms = _require_string_list(item["platforms"], f"{where}.platforms") if "platforms" in item else None
        allow_execute = _require_bool(item.get("allow_execute", True), f"{where}.allow_execute")
        timeout = item.get("timeout", 5.0)
        if isinstance(timeout, bool) or not isinstance(timeout, (int, float)) or not (0.5 <= float(timeout) <= 30):
            raise ConfigError(tr('{0}.timeout 必须在 0.5 到 30 秒之间', (where)))
        min_version = item.get("min_version")
        if min_version is not None and (not isinstance(min_version, str) or not re.match(r"^\d+(\.\d+){0,3}$", min_version)):
            raise ConfigError(tr('{0}.min_version 必须是类似 1.2.3 的版本号', (where)))
        hint = item.get("hint", "")
        if not isinstance(hint, str):
            raise ConfigError(tr('{0}.hint 必须是字符串', (where)))
        specs.append(
            mk_tool(
                tool_id, name.strip(), category.strip(), commands,
                version_args=version_args, paths=paths, hint=hint.strip(),
                min_version=min_version, platforms=platforms,
                allow_execute=allow_execute, timeout=float(timeout),
            )
        )

    # 最低版本覆盖 -----------------------------------------------------------
    minimums = cfg.get("minimum_versions", {})
    if not isinstance(minimums, dict):
        raise ConfigError(tr('minimum_versions 必须是对象（工具 id -> 版本号）'))
    min_by_id: Dict[str, str] = {}
    for tool_id, min_version in minimums.items():
        if not isinstance(tool_id, str) or not isinstance(min_version, str) or not re.match(r"^\d+(\.\d+){0,3}$", min_version):
            raise ConfigError(tr('minimum_versions 的键必须是工具 id，值必须是类似 1.2.3 的版本号'))
        if tool_id not in existing_ids:
            raise ConfigError(tr('minimum_versions 引用了未知工具：{0}', (tool_id)))
        min_by_id[tool_id] = min_version
    for index, spec in enumerate(specs):
        effective_min = min_by_id.get(spec.id, spec.min_version)
        if effective_min:
            specs[index] = replace(spec, min_version=effective_min)

    # 扩展检查项 -------------------------------------------------------------
    extra_reqs = cfg.get("extra_requirements", {})
    if not isinstance(extra_reqs, dict) or len(extra_reqs) > 20:
        raise ConfigError(tr('extra_requirements 必须是对象，且最多 20 个适配方向'))
    allowed_req = {"label", "any_tools", "any_apps", "required", "purpose", "hint", "special"}
    known_apps = {category for category, _pattern in APP_CATEGORY_PATTERNS}
    for profile_id, req_list in extra_reqs.items():
        if not isinstance(profile_id, str) or not re.match(r"^[a-z][a-z0-9_-]{1,31}$", profile_id):
            raise ConfigError(tr('extra_requirements 的键不是合法方向名：{0}', (repr(profile_id))))
        if not isinstance(req_list, list) or len(req_list) > 50:
            raise ConfigError(tr('extra_requirements.{0} 必须是数组，且最多 50 项', (profile_id)))
        if profile_id not in profiles:
            profiles[profile_id] = {
                "title": profile_id,
                "summary": tr('配置文件中的自定义检查项'),
                "requirements": [],
            }
        for index, req in enumerate(req_list):
            where = f"extra_requirements.{profile_id}[{index}]"
            if not isinstance(req, dict):
                raise ConfigError(tr('{0} 必须是对象', (where)))
            bad = sorted(set(req) - allowed_req)
            if bad:
                raise ConfigError(tr('{0} 有未知字段：{1}', (where), (', '.join(bad))))
            label = req.get("label")
            if not isinstance(label, str) or not label.strip():
                raise ConfigError(tr('{0}.label 必须是非空字符串', (where)))
            tools_list = _require_string_list(req["any_tools"], f"{where}.any_tools") if "any_tools" in req else []
            apps_list = _require_string_list(req["any_apps"], f"{where}.any_apps") if "any_apps" in req else []
            special = req.get("special")
            if special is not None and special not in ("ai_access", "python_packaging"):
                raise ConfigError(tr('{0}.special 目前只支持 ai_access 或 python_packaging', (where)))
            if not tools_list and not apps_list and special is None:
                raise ConfigError(tr('{0} 至少要配置 any_tools、any_apps 或 special', (where)))
            bad_tools = sorted(set(tools_list) - existing_ids)
            if bad_tools:
                raise ConfigError(tr('{0}.any_tools 引用了未知工具：{1}', (where), (', '.join(bad_tools))))
            bad_apps = sorted(set(apps_list) - known_apps)
            if bad_apps:
                raise ConfigError(tr('{0}.any_apps 引用了未知分类：{1}', (where), (', '.join(bad_apps))))
            required = _require_bool(req.get("required", True), f"{where}.required")
            for key in ("purpose", "hint"):
                if key in req and not isinstance(req[key], str):
                    raise ConfigError(tr('{0}.{1} 必须是字符串', (where), (key)))
            profiles[profile_id]["requirements"].append({
                "label": label.strip(),
                "any_tools": tools_list,
                "any_apps": apps_list,
                "special": special,
                "required": required,
                "purpose": str(req.get("purpose", "")).strip(),
                "hint": str(req.get("hint", "")).strip(),
            })

    # 适配方向选择 -----------------------------------------------------------
    if args.profiles is not None:
        selected = [item.strip().lower() for item in args.profiles.split(",") if item.strip()]
    elif "profiles" in cfg:
        selected = [item.strip().lower() for item in cfg["profiles"]]
    else:
        selected = list(profiles.keys())
    if not selected:
        raise ConfigError(tr('至少选择一个适配方向（--profiles web,python,ai）'))
    deduped: List[str] = []
    for item in selected:
        if item not in deduped:
            deduped.append(item)
    unknown_profiles = [item for item in deduped if item != "all" and item not in profiles]
    if unknown_profiles:
        raise ConfigError(
            tr('未知适配方向：') + ", ".join(unknown_profiles) + tr('；可用：') + ", ".join(list(profiles.keys()) + ["all"])
        )
    if "all" in deduped:
        selected = list(profiles.keys())
    else:
        selected = deduped

    # 输出格式与运行设置 ------------------------------------------------------
    if args.formats is not None:
        formats = [item.strip().lower() for item in args.formats.split(",") if item.strip()]
    elif "formats" in cfg:
        formats = [item.lower() for item in cfg["formats"]]
    else:
        formats = ["json", "md", "html"]
    if not formats or any(item not in ("json", "md", "html") for item in formats):
        raise ConfigError(tr('输出格式只能是 json、md、html 的组合'))
    formats = list(dict.fromkeys(formats))

    network_targets = cfg.get("network_targets", DEFAULT_NETWORK_TARGETS)
    if not isinstance(network_targets, list) or len(network_targets) > 20:
        raise ConfigError(tr('network_targets 必须是数组，且最多 20 项'))
    normalized_targets = []
    for index, target in enumerate(network_targets):
        if not isinstance(target, dict) or set(target) - {"label", "url"} or not isinstance(target.get("label"), str) or not isinstance(target.get("url"), str):
            raise ConfigError(tr('network_targets[{0}] 只能包含 label 和 url 两个字符串字段', (index)))
        label = target["label"].strip()
        url = target["url"].strip()
        parts = urllib.parse.urlsplit(url)
        if not label or len(label) > 40 or parts.scheme not in ("http", "https") or not parts.netloc:
            raise ConfigError(tr('network_targets[{0}] 需要合法的 http/https URL 和非空标签（≤40 字符）', (index)))
        normalized_targets.append({"label": label, "url": url})

    label_text = (args.label or "").strip()
    if len(label_text) > 60:
        raise ConfigError(tr('--label 最多 60 个字符'))
    label_text = clean_text(label_text, 60)
    settings = {
        "selected_profiles": selected,
        "network": (not args.no_network) and cfg.get("network", True),
        "network_timeout": float(cfg.get("network_timeout", 2.0)),
        "network_targets": normalized_targets,
        "formats": formats,
        "show_identity": bool(args.show_identity or cfg.get("show_identity", False)),
        "fail_on_unready": bool(args.fail_on_unready or cfg.get("fail_on_unready", False)),
        "label": label_text,
        "output_dir": Path(args.output_dir).expanduser() if args.output_dir else (Path.cwd() / "env-check-report"),
        "verbose": bool(args.verbose),
        "lang": (args.lang or cfg.get("lang") or "zh"),
        "config_path": str(cfg_path) if cfg_path else "",
    }
    return settings, specs, profiles


# ---------------------------------------------------------------------------
# 子进程与 Windows 注册表辅助
# ---------------------------------------------------------------------------
def _child_env() -> Dict[str, str]:
    env = os.environ.copy()
    env.update({
        "NO_COLOR": "1",
        "CLICOLOR": "0",
        "TERM": "dumb",
        "GIT_PAGER": "cat",
        "PAGER": "cat",
        "CI": "1",
        "NO_UPDATE_NOTIFIER": "1",
        "NPM_CONFIG_UPDATE_NOTIFIER": "false",
        "PYTHONIOENCODING": "utf-8",
    })
    return env


def _terminate_process_tree(proc: subprocess.Popen) -> None:
    """超时后尽量终止整个进程树，避免 .cmd 包装器派生的子进程继续占着管道。"""
    if IS_WINDOWS:
        try:
            taskkill = shutil.which("taskkill") or os.path.join(
                os.environ.get("SystemRoot", r"C:\Windows"), "System32", "taskkill.exe"
            )
            subprocess.run(
                [taskkill, "/F", "/T", "/PID", str(proc.pid)],
                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                timeout=2.0, check=False,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        except Exception:
            pass
    else:
        try:
            # start_new_session=True 让子进程成为进程组组长，pgid == pid。
            os.killpg(proc.pid, signal.SIGKILL)
        except Exception:
            pass
    try:
        proc.kill()
    except Exception:
        pass


def run_process_bytes(argv: Sequence[str], timeout: float = 5.0) -> Tuple[Optional[int], bytes, bytes]:
    kwargs: Dict[str, Any] = {}
    if IS_WINDOWS:
        kwargs["creationflags"] = (
            getattr(subprocess, "CREATE_NO_WINDOW", 0)
            | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
        )
    else:
        kwargs["start_new_session"] = True
    try:
        proc = subprocess.Popen(
            list(argv),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            env=_child_env(),
            **kwargs,
        )
    except OSError:
        return None, b"", b"OSERROR"
    try:
        out, err = proc.communicate(timeout=timeout)
        return proc.returncode, out or b"", err or b""
    except subprocess.TimeoutExpired:
        _terminate_process_tree(proc)
        try:
            proc.communicate(timeout=1.0)
        except subprocess.TimeoutExpired:
            for stream in (proc.stdout, proc.stderr):
                try:
                    if stream is not None:
                        stream.close()
                except Exception:
                    pass
        return None, b"", b"TIMEOUT"


def run_process(argv: Sequence[str], timeout: float = 5.0) -> Tuple[Optional[int], str, str]:
    code, out, err = run_process_bytes(argv, timeout)
    return code, safe_decode(out), safe_decode(err)


def _win_registry_value(root_name: str, subkey: str, value_name: str) -> Any:
    """读取一个字符串/DWORD 注册表值；任何失败返回 None，绝不抛出。"""
    if not IS_WINDOWS:
        return None
    try:
        import winreg
        root = winreg.HKEY_LOCAL_MACHINE if root_name == "HKLM" else winreg.HKEY_CURRENT_USER
        with winreg.OpenKey(root, subkey, 0, winreg.KEY_READ) as key:
            value, _ = winreg.QueryValueEx(key, value_name)
            return value
    except (OSError, ImportError, ValueError):
        return None


def _cpu_model() -> str:
    if IS_WINDOWS:
        value = _win_registry_value(
            "HKLM", r"HARDWARE\DESCRIPTION\System\CentralProcessor\0", "ProcessorNameString"
        )
        if isinstance(value, str) and value.strip():
            return clean_text(value, 120)
    elif IS_LINUX:
        try:
            with open("/proc/cpuinfo", "r", encoding="utf-8", errors="replace") as handle:
                for line in handle:
                    lower = line.lower()
                    if lower.startswith(("model", "hardware", "processor")) and ":" in line:
                        candidate = line.split(":", 1)[1].strip()
                        if candidate and not candidate.isdigit():
                            return clean_text(candidate, 120)
        except OSError:
            pass
    elif IS_MAC:
        code, out, _ = run_process(["sysctl", "-n", "machdep.cpu.brand_string"], timeout=2.0)
        if code == 0 and out.strip():
            return clean_text(out, 120)
    return clean_text(platform.processor() or platform.machine() or tr('未识别'), 120)


def _memory_info() -> Dict[str, Optional[int]]:
    total_mb: Optional[int] = None
    available_mb: Optional[int] = None
    try:
        if IS_WINDOWS:
            class MEMORYSTATUSEX(ctypes.Structure):
                _fields_ = [
                    ("dwLength", ctypes.c_ulong),
                    ("dwMemoryLoad", ctypes.c_ulong),
                    ("ullTotalPhys", ctypes.c_ulonglong),
                    ("ullAvailPhys", ctypes.c_ulonglong),
                    ("ullTotalPageFile", ctypes.c_ulonglong),
                    ("ullAvailPageFile", ctypes.c_ulonglong),
                    ("ullTotalVirtual", ctypes.c_ulonglong),
                    ("ullAvailVirtual", ctypes.c_ulonglong),
                    ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
                ]
            stat = MEMORYSTATUSEX()
            stat.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(stat)):
                total_mb = int(stat.ullTotalPhys // (1024 * 1024))
                available_mb = int(stat.ullAvailPhys // (1024 * 1024))
        elif IS_LINUX:
            values: Dict[str, int] = {}
            with open("/proc/meminfo", "r", encoding="utf-8", errors="replace") as handle:
                for line in handle:
                    parts = line.split()
                    if len(parts) >= 2 and parts[0].endswith(":"):
                        try:
                            values[parts[0][:-1]] = int(parts[1])
                        except ValueError:
                            pass
            if "MemTotal" in values:
                total_mb = values["MemTotal"] // 1024
            if "MemAvailable" in values:
                available_mb = values["MemAvailable"] // 1024
            elif all(key in values for key in ("MemFree", "Buffers", "Cached")):
                available_mb = (values["MemFree"] + values["Buffers"] + values["Cached"]) // 1024
        elif IS_MAC:
            code, out, _ = run_process(["sysctl", "-n", "hw.memsize"], timeout=2.0)
            if code == 0 and out.strip().isdigit():
                total_mb = int(out.strip()) // (1024 * 1024)
        else:
            page_size = os.sysconf("SC_PAGE_SIZE")
            total_pages = os.sysconf("SC_PHYS_PAGES")
            total_mb = int((page_size * total_pages) // (1024 * 1024))
    except (OSError, ValueError, AttributeError, ImportError, OverflowError):
        pass
    return {"total_mb": total_mb, "available_mb": available_mb}


def _disk_info() -> List[Dict[str, Any]]:
    cwd = os.getcwd()
    home = os.path.expanduser("~")
    root = (os.environ.get("SystemDrive", "C:") + os.sep) if IS_WINDOWS else os.sep
    candidates = [(tr('当前目录'), cwd), (tr('用户目录'), home), (tr('系统盘'), root)]
    seen_devices = set()
    result: List[Dict[str, Any]] = []
    for label, path in candidates:
        try:
            device = os.stat(path).st_dev
            if device in seen_devices:
                continue
            seen_devices.add(device)
            usage = shutil.disk_usage(path)
            total_mb = int(usage.total // (1024 * 1024))
            free_mb = int(usage.free // (1024 * 1024))
            used_percent = round((usage.used / usage.total) * 100, 1) if usage.total else None
            result.append({
                "label": label,
                "total_mb": total_mb,
                "free_mb": free_mb,
                "used_percent": used_percent,
            })
        except OSError:
            continue
    return result


def _collect_gpus() -> List[Dict[str, Any]]:
    nvidia_smi = shutil.which("nvidia-smi")
    if not nvidia_smi:
        return []
    code, out, _ = run_process(
        [nvidia_smi, "--query-gpu=name,memory.total,driver_version", "--format=csv,noheader,nounits"],
        timeout=5.0,
    )
    if code != 0:
        return []
    gpus: List[Dict[str, Any]] = []
    for line in out.splitlines()[:8]:
        parts = [part.strip() for part in line.split(",")]
        if len(parts) >= 3 and parts[0]:
            memory: Optional[int] = None
            try:
                memory = int(float(parts[1]))
            except ValueError:
                pass
            gpus.append({
                "name": clean_text(parts[0], 100),
                "memory_mb": memory,
                "driver": clean_text(parts[2], 40),
            })
    return gpus


def _detect_container() -> bool:
    if IS_WINDOWS:
        return False
    if os.path.exists("/.dockerenv") or os.path.exists("/run/.containerenv"):
        return True
    if env_is_set("container"):
        return True
    try:
        with open("/proc/1/cgroup", "r", encoding="utf-8", errors="replace") as handle:
            content = handle.read(16384).lower()
        return any(token in content for token in ("docker", "kubepods", "lxc", "podman", "containerd"))
    except OSError:
        return False


def _detect_wsl() -> bool:
    if IS_WINDOWS or not IS_LINUX:
        return False
    if env_is_set("WSL_DISTRO_NAME"):
        return True
    for path in ("/proc/version", "/proc/sys/kernel/osrelease"):
        try:
            with open(path, "r", encoding="utf-8", errors="replace") as handle:
                if "microsoft" in handle.read(4096).lower():
                    return True
        except OSError:
            pass
    return False


def _terminal_name() -> str:
    env = os.environ
    if env.get("WT_SESSION"):
        return "Windows Terminal"
    term_program = (env.get("TERM_PROGRAM") or "").strip()
    known = {
        "vscode": tr('VS Code 终端'),
        "iTerm.app": "iTerm2",
        "Apple_Terminal": "macOS Terminal",
        "WezTerm": "WezTerm",
        "ghostty": "Ghostty",
        "Hyper": "Hyper",
    }
    if term_program:
        return known.get(term_program, clean_text(term_program, 40))
    if env.get("PYCHARM_HOSTED"):
        return tr('PyCharm 终端')
    if env.get("TERM") and env.get("TERM") not in ("dumb",):
        return clean_text(env.get("TERM", ""), 40)
    return tr('未识别')


def _shell_name() -> str:
    if IS_WINDOWS:
        return os.path.basename(os.environ.get("ComSpec", "cmd.exe")) or "cmd.exe"
    return os.path.basename(os.environ.get("SHELL", "")) or tr('未识别')


def _timezone_display() -> str:
    try:
        now = _dt.datetime.now().astimezone()
        name = tr(now.tzname()) if now.tzname() else tr('未知时区')
        offset = now.strftime("%z")
        if len(offset) == 5 and offset[0] in "+-":
            offset = f"UTC{offset[:3]}:{offset[3:]}"
        return f"{name} ({offset})" if offset else name
    except Exception:
        return tr('未识别')


def _os_release() -> Dict[str, str]:
    values: Dict[str, str] = {}
    try:
        with open("/etc/os-release", "r", encoding="utf-8", errors="replace") as handle:
            for line in handle:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                key, value = line.split("=", 1)
                value = value.strip()
                if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
                    value = value[1:-1]
                values[key] = value
    except OSError:
        pass
    return values


def _is_admin() -> Optional[bool]:
    try:
        if IS_WINDOWS:
            return bool(ctypes.windll.shell32.IsUserAnAdmin())
        return os.geteuid() == 0
    except Exception:
        return None


def _windows_os_name(product: Any, build: Any, fallback_release: str = "10") -> str:
    """生成 Windows 产品名称；微软在 Win11 上仍把注册表 ProductName 保留为 Windows 10。"""
    name = clean_text(str(product or f"Windows {fallback_release}"), 80)
    if not name.lower().startswith("microsoft"):
        name = "Microsoft " + name
    try:
        build_num = int(str(build or "").strip())
    except (TypeError, ValueError):
        build_num = 0
    # Windows 11 的首个 build 是 22000；winver / 注册表 CurrentBuildNumber 可靠。
    if build_num >= 22000:
        if re.search(r"(?i)\bWindows 10\b", name):
            name = re.sub(r"(?i)\bWindows 10\b", "Windows 11", name, count=1)
        elif not product:
            name = "Microsoft Windows 11"
    return name


def collect_system() -> Dict[str, Any]:
    bits = 64 if sys.maxsize > 2 ** 32 else 32
    arch = platform.machine() or tr('未识别')
    os_info: Dict[str, Any] = {}
    if IS_WINDOWS:
        product = _win_registry_value(
            "HKLM", r"SOFTWARE\Microsoft\Windows NT\CurrentVersion", "ProductName"
        )
        current_version = _win_registry_value(
            "HKLM", r"SOFTWARE\Microsoft\Windows NT\CurrentVersion", "CurrentVersion"
        )
        display_version = _win_registry_value(
            "HKLM", r"SOFTWARE\Microsoft\Windows NT\CurrentVersion", "DisplayVersion"
        ) or _win_registry_value(
            "HKLM", r"SOFTWARE\Microsoft\Windows NT\CurrentVersion", "ReleaseId"
        )
        build = _win_registry_value(
            "HKLM", r"SOFTWARE\Microsoft\Windows NT\CurrentVersion", "CurrentBuildNumber"
        )
        ubr = _win_registry_value(
            "HKLM", r"SOFTWARE\Microsoft\Windows NT\CurrentVersion", "UBR"
        )
        name = _windows_os_name(product, build, platform.release())
        build_text = str(build) if build not in (None, "") else clean_text(platform.version(), 80)
        if ubr is not None:
            build_text = f"{build_text}.{ubr}" if build_text else str(ubr)
        os_info = {
            "family": "Windows",
            "name": name,
            "version": clean_text(str(display_version or current_version or platform.release()), 40),
            "build": clean_text(build_text, 80),
            "kernel": clean_text(platform.version(), 80),
            "architecture": arch,
            "bits": bits,
        }
    elif IS_MAC:
        version = platform.mac_ver()[0] or platform.release()
        os_info = {
            "family": "macOS",
            "name": f"macOS {version}".strip(),
            "version": version,
            "build": "",
            "kernel": clean_text(platform.release(), 80),
            "architecture": arch,
            "bits": bits,
        }
    elif IS_LINUX:
        release = _os_release()
        name = release.get("PRETTY_NAME") or release.get("NAME") or "Linux"
        os_info = {
            "family": "Linux",
            "name": clean_text(name, 90),
            "version": clean_text(release.get("VERSION_ID") or release.get("VERSION") or "", 60),
            "build": clean_text(release.get("VERSION_CODENAME") or "", 40),
            "kernel": clean_text(platform.release(), 80),
            "architecture": arch,
            "bits": bits,
        }
    else:
        os_info = {
            "family": platform.system() or tr('未知'),
            "name": clean_text(platform.platform(), 100),
            "version": platform.release(),
            "build": "",
            "kernel": clean_text(platform.version(), 80),
            "architecture": arch,
            "bits": bits,
        }

    try:
        hostname = socket.gethostname() or None
    except OSError:
        hostname = None
    try:
        username = getpass.getuser() or None
    except Exception:
        username = None
    locale_tuple = locale.getlocale()
    locale_name = ".".join([part for part in locale_tuple if part]) if locale_tuple else ""
    if not locale_name:
        locale_name = os.environ.get("LC_ALL") or os.environ.get("LANG") or tr('未识别')
    system = {
        "os": os_info,
        "identity": {"hostname": hostname, "username": username},
        "is_admin": _is_admin(),
        "is_wsl": _detect_wsl(),
        "is_container": _detect_container(),
        "cpu": {"model": _cpu_model(), "logical_cores": os.cpu_count()},
        "memory": _memory_info(),
        "disks": _disk_info(),
        "gpus": _collect_gpus(),
        "locale": clean_text(locale_name, 60),
        "encoding": clean_text(locale.getpreferredencoding(False) or tr('未识别'), 30),
        "fs_encoding": clean_text(sys.getfilesystemencoding() or tr('未识别'), 30),
        "timezone": _timezone_display(),
        "shell": clean_text(_shell_name(), 40),
        "terminal": clean_text(_terminal_name(), 50),
    }
    return system


def collect_python_runtime() -> Dict[str, Any]:
    modules: Dict[str, bool] = {}
    for module in ("ssl", "sqlite3", "venv", "ensurepip", "pip", "tkinter"):
        try:
            modules[module] = importlib.util.find_spec(module) is not None
        except (ImportError, AttributeError, ValueError):
            modules[module] = False
    ca_file = False
    ca_path = False
    loaded_cas: Optional[int] = None
    openssl = ""
    try:
        openssl = clean_text(getattr(ssl, "OPENSSL_VERSION", ""), 90)
        paths = ssl.get_default_verify_paths()
        if paths.cafile:
            ca_file = os.path.isfile(paths.cafile)
        if paths.capath:
            ca_path = os.path.isdir(paths.capath)
        try:
            context = ssl.create_default_context()
            if hasattr(context, "cert_store_stats"):
                stats = context.cert_store_stats()
                if isinstance(stats, dict):
                    count = stats.get("x509_ca", stats.get("x509"))
                    if isinstance(count, int):
                        loaded_cas = count
        except Exception:
            pass
    except Exception:
        pass
    is_frozen = bool(getattr(sys, "frozen", False))
    note = (
        tr('这是打包进 exe 的内嵌 Python 运行时，仅负责执行体检脚本，不代表系统 Python 环境（系统 Python 请看工具清单）。')
        if is_frozen else
        tr('这是运行脚本的 Python，不等于系统 PATH 中的开发用 Python。')
    )
    return {
        "version": platform.python_version(),
        "implementation": platform.python_implementation(),
        "executable": shorten_path(sys.executable),
        "frozen": is_frozen,
        "openssl": openssl,
        "modules": modules,
        "ca_bundle": {"file": ca_file, "directory": ca_path, "loaded_ca_count": loaded_cas},
        "note": note,
    }


def collect_dev_settings() -> List[Dict[str, Any]]:
    settings: List[Dict[str, Any]] = []
    if not IS_WINDOWS:
        return settings
    long_paths = _win_registry_value("HKLM", r"SYSTEM\CurrentControlSet\Control\FileSystem", "LongPathsEnabled")
    try:
        long_enabled = int(long_paths) == 1 if long_paths is not None else None
    except (TypeError, ValueError):
        long_enabled = None
    settings.append({
        "id": "long_paths",
        "label": tr('Windows 长路径支持'),
        "value": tr('已启用') if long_enabled else tr('未启用或未设置') if long_enabled is not None else tr('未读取'),
        "status": "ok" if long_enabled else "warn" if long_enabled is not None else "info",
        "hint": tr('如安装依赖时遇到路径过长错误，可在管理员 PowerShell 中启用 LongPathsEnabled（改动前先确认单位策略）。'),
    })
    dev_mode = _win_registry_value("HKLM", r"SOFTWARE\Microsoft\Windows\CurrentVersion\AppModelUnlock", "AllowDevelopmentWithoutDevLicense")
    try:
        dev_enabled = int(dev_mode) == 1 if dev_mode is not None else None
    except (TypeError, ValueError):
        dev_enabled = None
    settings.append({
        "id": "developer_mode",
        "label": tr('Windows 开发人员模式'),
        "value": tr('已启用') if dev_enabled else tr('未启用或未设置'),
        "status": "ok" if dev_enabled else "info",
        "hint": tr('仅在使用需要符号链接或开发人员功能的工具时按需启用。'),
    })
    exe = shutil.which("powershell") or shutil.which("powershell.exe")
    policy: Optional[str] = None
    if exe:
        code, out, _ = run_process(
            [exe, "-NoProfile", "-NonInteractive", "-Command", "[Console]::OutputEncoding=[Text.Encoding]::UTF8; Get-ExecutionPolicy"],
            timeout=7.0,
        )
        if code == 0:
            lines = [line.strip() for line in out.splitlines() if line.strip()]
            if lines:
                policy = clean_text(lines[0], 40)
    if policy:
        is_warn = policy.lower() in ("restricted", "allsigned")
        settings.append({
            "id": "execution_policy",
            "label": tr('PowerShell 执行策略'),
            "value": policy,
            "status": "warn" if is_warn else "ok",
            "hint": tr('受限策略可能阻止 npm.ps1 等脚本；是否调整请先确认单位策略。'),
        })
    else:
        settings.append({
            "id": "execution_policy",
            "label": tr('PowerShell 执行策略'),
            "value": tr('未读取'),
            "status": "info",
            "hint": "",
        })
    return settings


def collect_git(tools_by_id: Dict[str, Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    git_entry = tools_by_id.get("git")
    if not git_entry or not git_entry.get("present"):
        return {"installed": False}
    exe = shutil.which("git") or "git"

    def config_value(key: str) -> str:
        code, out, _ = run_process([exe, "config", "--get", key], timeout=3.0)
        if code != 0:
            return ""
        lines = [line.strip() for line in out.splitlines() if line.strip()]
        return lines[0] if lines else ""

    autocrlf = config_value("core.autocrlf")
    if autocrlf not in ("true", "false", "input"):
        autocrlf = tr('未设置') if not autocrlf else tr('自定义')
    branch = config_value("init.defaultBranch")
    if not re.match(r"^[A-Za-z0-9._/-]{1,40}$", branch or ""):
        branch = tr('未设置') if not branch else tr('自定义')
    key_count = 0
    for key_name in ("id_ed25519", "id_rsa", "id_ecdsa", "id_dsa"):
        for suffix in ("", ".pub"):
            try:
                if os.path.isfile(os.path.expanduser(os.path.join("~", ".ssh", key_name + suffix))):
                    key_count += 1
                    break
            except OSError:
                pass
    return {
        "installed": True,
        "user_name_set": bool(config_value("user.name")),
        "user_email_set": bool(config_value("user.email")),
        "core_autocrlf": autocrlf,
        "default_branch": branch,
        "ssh_key_found": key_count > 0,
        "ssh_key_types": key_count,
        "note": tr('只检测配置是否存在；不会记录 user.name、user.email 的具体内容。'),
    }


def collect_wsl(tools_by_id: Dict[str, Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    if not IS_WINDOWS:
        return None
    entry = tools_by_id.get("wsl")
    installed = bool(entry and entry.get("present"))
    result: Dict[str, Any] = {"installed": installed, "distros": [], "note": ""}
    if not installed:
        return result
    exe = shutil.which("wsl") or shutil.which("wsl.exe")
    if not exe:
        return result
    code, out_bytes, err_bytes = run_process_bytes([exe, "--list", "--quiet"], timeout=5.0)
    if code == 0:
        # 不同 WSL 版本可能输出 UTF-16LE 或 UTF-8；safe_decode 会按空字节判断。
        text = safe_decode(out_bytes)
        names = []
        for line in text.replace("\x00", "").splitlines():
            cleaned = clean_text(line, 50)
            if not cleaned:
                continue
            low = cleaned.lower()
            if "windows subsystem" in low or "wsl" == low or cleaned.startswith("请"):
                continue
            names.append(cleaned)
        result["distros"] = names[:20]
        if not names:
            result["note"] = tr('WSL 命令存在，但没有检测到已安装的发行版。')
    else:
        result["note"] = tr('WSL 命令存在，但未能列出已安装的发行版（可能尚未初始化）。')
    return result


APP_CATEGORY_COMPILED = [
    (category, re.compile(pattern, re.IGNORECASE))
    for category, pattern in APP_CATEGORY_PATTERNS
]


def _categorize_app(name: str) -> List[str]:
    if not name or APP_IGNORE_PATTERN.search(name):
        return []
    categories: List[str] = []
    for category, pattern in APP_CATEGORY_COMPILED:
        if pattern.search(name):
            categories.append(category)
    return categories


def _finish_apps(raw: List[Dict[str, str]]) -> List[Dict[str, Any]]:
    deduped: Dict[str, Dict[str, Any]] = {}
    for item in raw:
        name = clean_text(item.get("name", ""), 80)
        if not name:
            continue
        categories = _categorize_app(name)
        if not categories:
            continue
        version = clean_text(item.get("version", ""), 40) or None
        key = name.lower()
        if key in deduped:
            if not deduped[key].get("version") and version:
                deduped[key]["version"] = version
            continue
        deduped[key] = {"name": name, "version": version, "categories": categories}
    order = {category: index for index, (category, _) in enumerate(APP_CATEGORY_COMPILED)}
    result = sorted(
        deduped.values(),
        key=lambda app: (order.get(app["categories"][0], 99), app["name"].lower()),
    )
    return result[:80]


def _windows_apps() -> List[Dict[str, str]]:
    apps: List[Dict[str, str]] = []
    try:
        import winreg
    except ImportError:
        return apps
    subkey = r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"
    views = [0]
    try:
        if sys.maxsize > 2 ** 32:
            views = [winreg.KEY_WOW64_64KEY, winreg.KEY_WOW64_32KEY]
    except Exception:
        pass
    roots = [(winreg.HKEY_LOCAL_MACHINE, "HKLM"), (winreg.HKEY_CURRENT_USER, "HKCU")]
    for root, _root_name in roots:
        for view in views:
            access = winreg.KEY_READ | (view or 0)
            try:
                with winreg.OpenKey(root, subkey, 0, access) as parent:
                    count = winreg.QueryInfoKey(parent)[0]
                    for index in range(min(count, 4000)):
                        try:
                            child_name = winreg.EnumKey(parent, index)
                            with winreg.OpenKey(parent, child_name) as child:
                                def read_value(value_name: str) -> Any:
                                    try:
                                        return winreg.QueryValueEx(child, value_name)[0]
                                    except (OSError, ValueError):
                                        return None

                                display = read_value("DisplayName")
                                if not isinstance(display, str) or not display.strip():
                                    continue
                                system_component = read_value("SystemComponent")
                                if isinstance(system_component, int) and system_component == 1:
                                    continue
                                parent_name = read_value("ParentKeyName")
                                if parent_name:
                                    continue
                                release_type = read_value("ReleaseType")
                                if isinstance(release_type, str) and re.search(
                                    r"update|hotfix|security", release_type, re.IGNORECASE
                                ):
                                    continue
                                if APP_IGNORE_PATTERN.search(display):
                                    continue
                                version = read_value("DisplayVersion")
                                apps.append({
                                    "name": display,
                                    "version": str(version) if isinstance(version, (str, int, float)) else "",
                                })
                        except (OSError, ValueError):
                            continue
            except (OSError, ValueError):
                continue
    return _finish_apps(apps)


def _mac_apps() -> List[Dict[str, str]]:
    apps: List[Dict[str, str]] = []
    try:
        import plistlib
    except ImportError:
        return apps
    for directory in ("/Applications", "/System/Applications", os.path.expanduser("~/Applications")):
        try:
            entries = list(os.scandir(directory))
        except OSError:
            continue
        for entry in entries[:1500]:
            if not entry.name.lower().endswith(".app"):
                continue
            fallback_name = entry.name[:-4]
            display = fallback_name
            version = ""
            try:
                with open(os.path.join(entry.path, "Contents", "Info.plist"), "rb") as handle:
                    info = plistlib.load(handle)
                display = str(info.get("CFBundleDisplayName") or info.get("CFBundleName") or fallback_name)
                version = str(info.get("CFBundleShortVersionString") or info.get("CFBundleVersion") or "")
            except Exception:
                pass
            if _categorize_app(display):
                apps.append({"name": display, "version": version})
    return _finish_apps(apps)


def _linux_apps() -> List[Dict[str, str]]:
    apps: List[Dict[str, str]] = []
    directories = [
        "/usr/share/applications",
        "/usr/local/share/applications",
        "/var/lib/flatpak/exports/share/applications",
        os.path.expanduser("~/.local/share/applications"),
        os.path.expanduser("~/.local/share/flatpak/exports/share/applications"),
    ]
    for directory in directories:
        try:
            entries = list(os.scandir(directory))
        except OSError:
            continue
        for entry in entries[:2500]:
            if not entry.name.endswith(".desktop") or not entry.is_file():
                continue
            name = ""
            hidden = False
            try:
                with open(entry.path, "r", encoding="utf-8", errors="replace") as handle:
                    for _ in range(120):
                        line = handle.readline()
                        if not line:
                            break
                        stripped = line.strip()
                        if stripped.startswith("Name=") and not name:
                            name = stripped[5:].strip()
                        elif stripped in ("NoDisplay=true", "Hidden=true"):
                            hidden = True
            except OSError:
                continue
            if name and not hidden and _categorize_app(name):
                apps.append({"name": name, "version": ""})
    return _finish_apps(apps)


def collect_apps() -> List[Dict[str, Any]]:
    try:
        if IS_WINDOWS:
            return _windows_apps()
        if IS_MAC:
            return _mac_apps()
        if IS_LINUX:
            return _linux_apps()
    except Exception:
        return []
    return []


# ---------------------------------------------------------------------------
# 工具发现与版本探测
# ---------------------------------------------------------------------------
def _expand_template_path(raw: str) -> Optional[str]:
    mappings = {
        "HOME": os.path.expanduser("~"),
        "PROGRAMFILES": os.environ.get("ProgramFiles") or os.environ.get("PROGRAMFILES") or "",
        "PROGRAMFILES_X86": os.environ.get("ProgramFiles(x86)") or os.environ.get("PROGRAMFILES(X86)") or "",
        "LOCALAPPDATA": os.environ.get("LOCALAPPDATA") or "",
        "SYSTEMROOT": os.environ.get("SystemRoot") or os.environ.get("SYSTEMROOT") or "",
        "PROGRAMDATA": os.environ.get("ProgramData") or os.environ.get("PROGRAMDATA") or "",
    }
    missing = False

    def substitute(match: re.Match) -> str:
        nonlocal missing
        key = match.group(1)
        value = mappings.get(key)
        if not value:
            missing = True
            return match.group(0)
        return value

    expanded = re.sub(r"\{([A-Z0-9_]+)\}", substitute, raw)
    if missing or not expanded:
        return None
    return os.path.normpath(expanded)


def _resolve_tool_path(spec: ToolSpec) -> Optional[str]:
    if spec.platforms and PLATFORM_ID not in spec.platforms:
        return None
    for command in spec.commands:
        found = shutil.which(command)
        if found:
            return found
    for template in spec.paths:
        candidate = _expand_template_path(template)
        if candidate and os.path.isfile(candidate):
            return candidate
    return None


def _which_all(command: str) -> List[str]:
    """按 PATH 顺序返回同名命令的全部匹配，用于处理 Windows 的商店别名占位。"""
    results: List[str] = []
    seen = set()
    raw_path = os.environ.get("PATH") or os.environ.get("Path") or ""
    for entry in raw_path.split(os.pathsep):
        directory = entry.strip().strip('"')
        if not directory:
            continue
        try:
            found = shutil.which(command, path=directory)
        except (OSError, ValueError):
            found = None
        if not found:
            continue
        key = os.path.normcase(os.path.abspath(found))
        if key not in seen:
            seen.add(key)
            results.append(found)
    if not results:
        try:
            found = shutil.which(command)
        except (OSError, ValueError):
            found = None
        if found:
            results.append(found)
    return results


def _empty_tool_result(spec: ToolSpec, note: str) -> Dict[str, Any]:
    result: Dict[str, Any] = {
        "id": spec.id,
        "name": tr(spec.name),
        "category": spec.category,
        "present": False,
        "path": None,
        "version": None,
        "min_version": spec.min_version,
        "version_ok": None,
        "note": note,
    }
    return result


def _python_module_pip(python_exe: str, timeout: float = 8.0) -> Tuple[bool, Optional[str], str]:
    """实测指定 Python 解释器能否通过 python -m pip 调用 pip。"""
    code, out, err = run_process([python_exe, "-m", "pip", "--version"], timeout=timeout)
    combined = (out or "") + "\n" + (err or "")
    version = extract_version(combined)
    return (code == 0 and bool(version)), version, combined


def _append_tool_note(result: Dict[str, Any], text: str) -> None:
    note = result.get("note") or ""
    result["note"] = (note + "；" + text) if note else text


def _probe_pip_via_python(spec: ToolSpec) -> Optional[Dict[str, Any]]:
    """PATH 中没有 pip/pip3 脚本时，尝试用真实 Python 的 python -m pip 提供能力。"""
    candidates: List[str] = []
    for command in ("python", "python3"):
        try:
            for found in _which_all(command):
                key = os.path.normcase(os.path.abspath(found))
                if key not in [os.path.normcase(os.path.abspath(p)) for p in candidates]:
                    candidates.append(found)
        except (OSError, ValueError):
            continue
    for py_exe in candidates[:4]:
        try:
            ok, version, _ = _python_module_pip(py_exe, timeout=max(spec.timeout, 8.0))
        except Exception:
            ok, version = False, None
        if ok and version:
            result: Dict[str, Any] = {
                "id": spec.id,
                "name": tr(spec.name),
                "category": spec.category,
                "present": True,
                "path": shorten_path(py_exe),
                "version": version,
                "min_version": spec.min_version,
                "version_ok": (not version_lt(version, spec.min_version)) if spec.min_version else None,
                "note": tr('通过 python -m pip 提供（对应解释器：{0}）', (shorten_path(py_exe))),
            }
            return result
    return None


def probe_tool(spec: ToolSpec) -> Dict[str, Any]:
    if spec.platforms and PLATFORM_ID not in spec.platforms:
        return _empty_tool_result(spec, tr('当前平台不适用'))
    try:
        executable = _resolve_tool_path(spec)
    except Exception:
        executable = None
    if not executable:
        if spec.id in ("pip", "pip3"):
            module_result = _probe_pip_via_python(spec)
            if module_result is not None:
                return module_result
        return _empty_tool_result(spec, tr('未在 PATH 或常见安装位置找到'))

    result: Dict[str, Any] = {
        "id": spec.id,
        "name": tr(spec.name),
        "category": spec.category,
        "present": True,
        "path": shorten_path(executable),
        "version": None,
        "min_version": spec.min_version,
        "version_ok": None,
        "note": "",
    }
    if not spec.allow_execute:
        result["note"] = tr('已定位程序；未执行版本探测')
        return result
    code, out, err = run_process([executable] + list(spec.version_args), timeout=spec.timeout)
    combined = (out or "") + "\n" + (err or "")
    version = extract_version(combined)
    # Windows 的 Microsoft Store 会给 python / python3 放一个“执行别名”占位程序。
    # 它存在于 PATH 中，但运行只会提示去商店安装，不能当成已安装 Python。
    alias_like = (
        IS_WINDOWS
        and spec.id in ("python", "python3")
        and not version
        and "windowsapps" in os.path.normcase(executable)
        and code != 0
    )
    if alias_like:
        # 别名可能排在真实 Python 前面；继续按 PATH 顺序找后面的真实解释器。
        original_key = os.path.normcase(os.path.abspath(executable))
        for command in spec.commands:
            for alternate in _which_all(command):
                alternate_key = os.path.normcase(os.path.abspath(alternate))
                if alternate_key == original_key or "windowsapps" in alternate_key:
                    continue
                alt_code, alt_out, alt_err = run_process(
                    [alternate] + list(spec.version_args), timeout=spec.timeout
                )
                alt_version = extract_version((alt_out or "") + "\n" + (alt_err or ""))
                if alt_version:
                    executable = alternate
                    code, out, err, version = alt_code, alt_out, alt_err, alt_version
                    result["path"] = shorten_path(executable)
                    break
            if version:
                break
    if alias_like and not version:
        alias_result = _empty_tool_result(spec, tr('仅找到 Microsoft Store 执行别名，Python 尚未真正安装'))
        alias_result["note"] = tr('仅找到 Microsoft Store 执行别名，Python 尚未真正安装')
        return alias_result
    # Windows 自带一个 wsl.exe 占位入口；组件未启用时它仍存在但各命令会失败。
    if IS_WINDOWS and spec.id == "wsl" and code != 0 and version is None:
        status_code, _status_out, _status_err = run_process([executable, "--status"], timeout=4.0)
        if status_code != 0:
            absent = _empty_tool_result(spec, tr('找到 wsl.exe，但 WSL 组件未启用或不可用'))
            absent["note"] = tr('找到 wsl.exe，但 WSL 组件未启用或不可用')
            return absent
    result["version"] = version
    if code is None:
        if err.strip() == "TIMEOUT":
            result["note"] = tr('已找到程序，但版本探测超时')
        else:
            result["note"] = tr('已找到程序，但无法执行版本探测')
    elif version is None:
        result["note"] = tr('已找到程序，但未能识别版本号') if code == 0 else tr('已找到程序，版本探测返回非零退出码')
    elif code != 0:
        result["note"] = tr('已找到程序，版本探测返回非零退出码')
    if spec.min_version and version:
        result["version_ok"] = not version_lt(version, spec.min_version)
    if spec.id in ("python", "python3"):
        try:
            pip_ok, pip_ver, _ = _python_module_pip(executable, timeout=max(spec.timeout, 8.0))
        except Exception:
            pip_ok, pip_ver = False, None
        result["pip_module"] = {"available": bool(pip_ok), "version": pip_ver}
        _append_tool_note(result, f"python -m pip {tr('可用 ') + pip_ver if pip_ok and pip_ver else tr('不可用')}")
    elif spec.id in ("pip", "pip3") and version:
        py_match = re.search(r"\(\s*python\s+([0-9]+(?:\.[0-9]+){1,3})\s*\)", combined, re.IGNORECASE)
        if py_match:
            result['bound_python'] = py_match.group(1)
            _append_tool_note(result, tr('绑定 Python {0}', (py_match.group(1))))
    return result


def collect_tools(specs: Sequence[ToolSpec], workers: int = 8) -> List[Dict[str, Any]]:
    def safe_probe(spec: ToolSpec) -> Dict[str, Any]:
        try:
            return probe_tool(spec)
        except Exception:
            return _empty_tool_result(spec, tr('探测出现异常，已跳过'))

    results: List[Dict[str, Any]] = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, min(workers, len(specs) or 1))) as pool:
        for entry in pool.map(safe_probe, specs):
            results.append(entry)
    return results


# ---------------------------------------------------------------------------
# 环境变量、代理、镜像与 Git 状态
# ---------------------------------------------------------------------------
def _env_entries_matching(logical_names: Sequence[str]) -> List[Tuple[str, str]]:
    wanted = {name.upper() for name in logical_names}
    found: List[Tuple[str, str]] = []
    for key, value in os.environ.items():
        if key.upper() in wanted and value.strip():
            found.append((key, value.strip()))
    return found


def _proxy_count(value: str) -> int:
    return len([item for item in re.split(r"[,\s]+", value.strip()) if item])


def _windows_system_proxy() -> Optional[Dict[str, Any]]:
    if not IS_WINDOWS:
        return None
    subkey = r"Software\Microsoft\Windows\CurrentVersion\Internet Settings"
    enable = _win_registry_value("HKCU", subkey, "ProxyEnable")
    server = _win_registry_value("HKCU", subkey, "ProxyServer")
    pac = _win_registry_value("HKCU", subkey, "AutoConfigURL")
    try:
        enabled: Optional[bool] = int(enable) == 1 if enable is not None else None
    except (TypeError, ValueError):
        enabled = None
    servers: List[str] = []
    if enabled and isinstance(server, str) and server.strip():
        for part in server.split(";"):
            part = part.strip()
            if not part:
                continue
            if "=" in part:
                scheme, address = part.split("=", 1)
                servers.append(f"{scheme.strip()}={sanitize_url(address, keep_path=False)}")
            else:
                servers.append(sanitize_url(part, keep_path=False))
    return {"enabled": enabled, "servers": servers, "pac_configured": bool(isinstance(pac, str) and pac.strip())}


def _mirror_value(name: str, value: str) -> str:
    stripped = value.strip()
    if re.search(r"[\s,]", stripped):
        return tr('（已设置，内容已隐藏）')
    if stripped.lower().startswith(("http://", "https://")):
        return sanitize_url(stripped, keep_path=False)
    return tr('（已设置，内容已隐藏）')


def collect_environment() -> Dict[str, Any]:
    proxies: List[Dict[str, Any]] = []
    for key, value in sorted(_env_entries_matching(PROXY_ENV_NAMES), key=lambda item: item[0].upper()):
        if key.upper() == "NO_PROXY":
            safe_value = tr('{0} 项（已隐藏）', (_proxy_count(value)))
        else:
            safe_value = sanitize_url(value, keep_path=False, allow_bare_host=True)
        proxies.append({"name": key, "value": safe_value})

    raw_path = os.environ.get("PATH") or os.environ.get("Path") or ""
    path_parts = [part.strip().strip('"') for part in raw_path.split(os.pathsep) if part.strip()]
    normalized_parts = []
    for part in path_parts:
        try:
            normalized_parts.append(os.path.normcase(os.path.normpath(os.path.expandvars(os.path.expanduser(part)))))
        except Exception:
            normalized_parts.append(part)
    missing_dirs = 0
    for part in path_parts:
        try:
            if not os.path.isdir(os.path.expandvars(os.path.expanduser(part))):
                missing_dirs += 1
        except OSError:
            missing_dirs += 1
    path_report = {
        "entry_count": len(path_parts),
        "duplicate_count": len(normalized_parts) - len(set(normalized_parts)),
        "missing_directory_count": missing_dirs,
    }

    mirrors: List[Dict[str, str]] = []
    for key, value in sorted(_env_entries_matching(MIRROR_ENV_NAMES), key=lambda item: item[0].upper()):
        mirrors.append({"name": key, "value": _mirror_value(key, value)})

    endpoints: List[Dict[str, str]] = []
    for key, value in sorted(_env_entries_matching(ENDPOINT_ENV_NAMES), key=lambda item: item[0].upper()):
        endpoints.append({"name": key, "value": sanitize_url(value, keep_path=False, allow_bare_host=True)})

    configured_keys = []
    for vendor, env_name in AI_KEY_ENV:
        if env_is_set(env_name):
            configured_keys.append({"vendor": vendor, "name": env_name})

    active_venv = env_is_set("VIRTUAL_ENV")
    active_conda = env_is_set("CONDA_PREFIX")
    return {
        "path": path_report,
        "proxies": proxies,
        "windows_system_proxy": _windows_system_proxy(),
        "package_mirrors": mirrors,
        "custom_endpoints": endpoints,
        "ai_keys": {
            "configured": configured_keys,
            "checked_count": len(AI_KEY_ENV),
            "note": tr('只检查环境变量是否存在且非空；不读取、不记录变量值，也不验证额度和有效性。'),
        },
        "active_venv": active_venv,
        "active_conda": active_conda,
    }


# ---------------------------------------------------------------------------
# 网络连通性与本地 Ollama
# ---------------------------------------------------------------------------
def _network_error_label(exc: BaseException) -> str:
    reason = getattr(exc, "reason", exc)
    text = str(reason).lower()
    if isinstance(reason, socket.gaierror) or "getaddrinfo" in text or "name or service not known" in text:
        return tr('DNS 解析失败')
    if isinstance(reason, (socket.timeout, TimeoutError)) or "timed out" in text or "timeout" in text:
        return tr('连接超时')
    if isinstance(reason, ssl.SSLError) or "certificate" in text or "ssl" in text:
        return tr('TLS 或证书错误')
    if isinstance(reason, ConnectionRefusedError) or "refused" in text:
        return tr('连接被拒绝')
    if isinstance(reason, ConnectionResetError) or "reset" in text:
        return tr('连接被重置')
    return tr('网络不可达或代理异常')


def _http_status(
    url: str,
    method: str,
    timeout: float,
    extra_headers: Optional[Dict[str, str]] = None,
) -> Tuple[Optional[int], Any, Optional[BaseException]]:
    headers = {
        "User-Agent": f"env-check/{TOOL_VERSION} (read-only connectivity probe)",
        "Accept": "*/*",
    }
    if extra_headers:
        headers.update(extra_headers)
    request = urllib.request.Request(url, headers=headers, method=method)
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return response.getcode(), response.headers, None
    except urllib.error.HTTPError as exc:
        code = exc.code
        response_headers = exc.headers
        try:
            exc.close()
        except Exception:
            pass
        return code, response_headers, None
    except (urllib.error.URLError, socket.timeout, ssl.SSLError, OSError) as exc:
        return None, None, exc
    except ValueError as exc:
        return None, None, exc


def _probe_network_target(target: Dict[str, str], timeout: float) -> Tuple[Dict[str, Any], Optional[float]]:
    url = target["url"]
    started = time.monotonic()
    code, headers, exc = _http_status(url, "HEAD", timeout)
    if exc is None and code in (403, 405, 501):
        code, headers, exc = _http_status(url, "GET", timeout, {"Range": "bytes=0-0"})
    latency_ms = int(round((time.monotonic() - started) * 1000))
    entry: Dict[str, Any] = {
        "label": target["label"],
        "url": sanitize_url(url, keep_path=True, allow_bare_host=False),
        "status": "fail",
        "http_status": None,
        "latency_ms": latency_ms,
        "detail": "",
    }
    skew: Optional[float] = None
    if exc is not None:
        entry["detail"] = _network_error_label(exc)
        return entry, None
    entry["http_status"] = code
    entry["latency_ms"] = latency_ms
    if code is not None and 200 <= code < 400:
        entry["status"] = "ok"
        entry["detail"] = f"HTTP {code}"
        try:
            date_value = headers.get("Date") if headers is not None else None
            if date_value:
                server_time = email.utils.parsedate_to_datetime(date_value)
                if server_time.tzinfo is None:
                    server_time = server_time.replace(tzinfo=_dt.timezone.utc)
                now_utc = _dt.datetime.now(_dt.timezone.utc)
                skew = (server_time - now_utc).total_seconds()
        except Exception:
            skew = None
    elif code is not None:
        entry["status"] = "warn"
        entry["detail"] = tr('HTTP {0}（服务可达但返回错误）', (code))
    else:
        entry["detail"] = tr('没有收到 HTTP 状态码')
    return entry, skew


def collect_network(targets: Sequence[Dict[str, str]], timeout: float) -> Dict[str, Any]:
    if not targets:
        return {
            "enabled": True, "targets": [], "ok_count": 0, "warn_count": 0,
            "fail_count": 0, "clock_skew_seconds": None,
        }
    # 用守护线程给每个目标施加“总时限”。urllib 的 timeout 是按单次 socket
    # 操作计算的；一个域名解析到多个地址时，总耗时可能是 timeout 的数倍。
    # 每个目标最多做 HEAD 与极小 GET 两次尝试，因此总等待上限是
    # 2 * timeout + 0.5 秒；迟到的线程被忽略。
    holders: List[Dict[str, Any]] = [{} for _ in targets]

    def worker(target: Dict[str, str], holder: Dict[str, Any]) -> None:
        try:
            entry, skew = _probe_network_target(target, timeout)
        except Exception as exc:
            entry = {
                "label": target["label"],
                "url": sanitize_url(target["url"], keep_path=False, allow_bare_host=False),
                "status": "fail",
                "http_status": None,
                "latency_ms": None,
                "detail": _network_error_label(exc),
            }
            skew = None
        holder["entry"] = entry
        holder["skew"] = skew

    threads: List[threading.Thread] = []
    for index, target in enumerate(targets):
        thread = threading.Thread(
            target=worker, args=(target, holders[index]),
            name=f"env-check-net-{index}", daemon=True,
        )
        thread.start()
        threads.append(thread)
    total_budget = float(timeout) * 2.0 + 0.5
    deadline = time.monotonic() + total_budget
    for thread in threads:
        remaining = deadline - time.monotonic()
        if remaining > 0:
            thread.join(remaining)

    entries: List[Dict[str, Any]] = []
    skews: List[float] = []
    for index, target in enumerate(targets):
        entry = holders[index].get("entry")
        skew = holders[index].get("skew")
        if entry is None:
            entry = {
                "label": target["label"],
                "url": sanitize_url(target["url"], keep_path=True, allow_bare_host=False),
                "status": "fail",
                "http_status": None,
                "latency_ms": int(round(total_budget * 1000)),
                "detail": tr('连接超时（达到单目标总时限）'),
            }
            skew = None
        entries.append(entry)
        if skew is not None and abs(skew) < 86400:
            skews.append(skew)
    skews.sort()
    median_skew: Optional[int] = None
    if skews:
        middle = skews[len(skews) // 2]
        median_skew = int(round(middle))
    return {
        "enabled": True,
        "targets": entries,
        "ok_count": sum(1 for item in entries if item["status"] == "ok"),
        "warn_count": sum(1 for item in entries if item["status"] == "warn"),
        "fail_count": sum(1 for item in entries if item["status"] == "fail"),
        "clock_skew_seconds": median_skew,
    }


def collect_ollama(tools_by_id: Dict[str, Dict[str, Any]]) -> Dict[str, Any]:
    entry = tools_by_id.get("ollama")
    result: Dict[str, Any] = {
        "installed": bool(entry and entry.get("present")),
        "service_status": "unavailable",
        "models": [],
        "model_count": 0,
        "endpoint": "http://127.0.0.1:11434",
        "note": "",
    }
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    request = urllib.request.Request(
        "http://127.0.0.1:11434/api/tags",
        headers={"Accept": "application/json", "User-Agent": f"env-check/{TOOL_VERSION}"},
    )
    try:
        with opener.open(request, timeout=1.5) as response:
            if response.getcode() != 200:
                result["note"] = tr('本地 Ollama 端口有响应，但状态码不是 200。')
                return result
            payload = json.loads(response.read(2 * 1024 * 1024).decode("utf-8", "replace"))
            models = payload.get("models") if isinstance(payload, dict) else None
            if not isinstance(models, list):
                result["note"] = tr('本地 11434 端口有响应，但不像 Ollama 的模型列表。')
                return result
            names: List[str] = []
            for model in models[:30]:
                if isinstance(model, dict):
                    name = model.get("name") or model.get("model")
                    if isinstance(name, str) and name.strip():
                        names.append(clean_text(name, 80))
            result["service_status"] = "ok"
            result["models"] = names
            result["model_count"] = len(models)
            if not models:
                result["note"] = tr('Ollama 服务在线，但还没有下载任何模型。')
    except (urllib.error.URLError, socket.timeout, TimeoutError, ssl.SSLError, OSError, ValueError, json.JSONDecodeError):
        result["note"] = tr('未发现运行在 127.0.0.1:11434 的本地 Ollama 服务。')
    if env_is_set("OLLAMA_HOST"):
        result["note"] = (result["note"] + tr(' 已设置 OLLAMA_HOST；本地检测仍只访问 127.0.0.1:11434。')).strip()
    return result


# ---------------------------------------------------------------------------
# 适配判定
# ---------------------------------------------------------------------------
def _describe_tool_hits(entries: Sequence[Dict[str, Any]], limit: int = 3) -> str:
    parts = []
    for entry in entries[:limit]:
        version = entry.get("version")
        parts.append(f"{entry['name']} {version}".strip() if version else entry["name"])
    text = tr("、").join(parts)
    if len(entries) > limit:
        text += tr(' 等 {0} 项', (len(entries)))
    return text


def _describe_app_hits(apps: Sequence[Dict[str, Any]], limit: int = 3) -> str:
    parts = []
    for app in apps[:limit]:
        version = app.get("version")
        parts.append(f"{app['name']} {version}".strip() if version else app["name"])
    text = tr("、").join(parts)
    if len(apps) > limit:
        text += tr(' 等 {0} 项', (len(apps)))
    return text


def _evaluate_ai_access(
    req: Dict[str, Any],
    tool_entries: Sequence[Dict[str, Any]],
    apps: Sequence[Dict[str, Any]],
    env_info: Dict[str, Any],
    ollama_result: Dict[str, Any],
) -> Dict[str, Any]:
    configured = env_info["ai_keys"]["configured"]
    local_ready = (
        ollama_result.get("service_status") == "ok"
        and int(ollama_result.get("model_count") or 0) > 0
    )
    has_ai_client = any(
        entry.get("present") and entry.get("category") == "ai" for entry in tool_entries
    ) or any("ai" in app.get("categories", []) for app in apps) or ollama_result.get("service_status") == "ok"
    result: Dict[str, Any] = {
        "label": tr(str(req["label"])),
        "required": bool(req.get("required", True)),
        "status": "missing",
        "detail": "",
        "hint": tr(str( tr(str(req.get("hint")), ""))),
        "purpose": tr(str(req.get("purpose", ""))),
    }
    if configured or local_ready:
        parts = []
        if configured:
            names = [item["name"] for item in configured[:4]]
            key_text = tr("、").join(names)
            if len(configured) > 4:
                key_text += tr(' 等 {0} 个', (len(configured)))
            parts.append(tr('已配置环境变量：{0}', (key_text)))
        if local_ready:
            parts.append(tr('Ollama 本地服务可用（{0} 个模型）', (ollama_result['model_count'])))
        result["status"] = "ok"
        result["detail"] = tr("；").join(parts)
    elif has_ai_client:
        result["status"] = "warn"
        result["detail"] = tr('已发现 AI 客户端，但登录/订阅状态无法自动验证；未检测到 API Key 环境变量或带模型的本地 Ollama')
    else:
        result["status"] = "missing"
        result["detail"] = tr('未检测到 API Key 环境变量、带模型的本地 Ollama，也未发现 AI 客户端')
    return result


def _evaluate_python_packaging(
    req: Dict[str, Any],
    tools_by_id: Dict[str, Dict[str, Any]],
    specs_by_id: Dict[str, ToolSpec],
) -> Dict[str, Any]:
    """Python 包管理判定：结合实测的 python -m pip 与 PATH 中的 pip/uv/Poetry/Conda。"""
    required = bool(req.get("required", True))
    keys = list(req.get("any_tools", []))
    tool_hits = [
        tools_by_id[tool_id]
        for tool_id in keys
        if tool_id in tools_by_id and tools_by_id[tool_id].get("present")
    ]
    pip_spec = specs_by_id.get("pip")
    min_pip = pip_spec.min_version if pip_spec and pip_spec.min_version else "23.0"

    module_entry: Optional[Dict[str, Any]] = None
    for py_id in ("python", "python3"):
        py_entry = tools_by_id.get(py_id)
        if not py_entry or not py_entry.get("present"):
            continue
        pip_mod = py_entry.get("pip_module") or {}
        if not pip_mod.get("available"):
            continue
        mod_version = pip_mod.get("version")
        module_entry = {
            "id": "python_module_pip",
            "name": "python -m pip",
            "present": True,
            "version": mod_version,
            "min_version": min_pip,
            "version_ok": (not version_lt(mod_version, min_pip)) if mod_version else None,
            "note": "",
        }
        break

    combined_hits = ([module_entry] + tool_hits) if module_entry is not None else list(tool_hits)
    current_tools = [entry for entry in combined_hits if entry.get("version_ok") is not False]
    outdated_tools = [entry for entry in combined_hits if entry.get("version_ok") is False]
    result: Dict[str, Any] = {
        "label": tr(str(req["label"])),
        "required": required,
        "status": "missing",
        "detail": "",
        "hint": tr(str( tr(str(req.get("hint")), ""))),
        "purpose": tr(str(req.get("purpose", ""))),
    }
    if not result["hint"] and keys:
        spec = specs_by_id.get(keys[0])
        result["hint"] = spec.hint if spec else ""

    if current_tools:
        result["status"] = "ok"
        detail = _describe_tool_hits(current_tools)
        # 若 PATH 中独立 pip 绑定的 Python 与主 python 版本不一致，给出明确提示。
        primary_py = tools_by_id.get("python") or tools_by_id.get("python3") or {}
        py_ver = str(primary_py.get("version") or "")
        py_mm = ".".join(py_ver.split(".")[:2]) if py_ver else ""
        for e in current_tools:
            if e.get('id') not in ('pip', 'pip3') or not py_mm:
                continue
            bound_py = e.get('bound_python')
            if bound_py and bound_py != py_mm:
                detail += tr('（注意：独立 pip 绑定 Python {0}，与主 Python {1} 不同）', (bound_py), (py_mm))
            break
        result["detail"] = detail
        return result
    if outdated_tools:
        first = outdated_tools[0]
        result["status"] = "warn"
        result["detail"] = (
            f"{first['name']} {first.get('version') or ''}".strip()
            + tr('，低于建议最低版本 {0}', (first.get('min_version') or ''))
        )
        return result
    result["detail"] = tr('未检测到可用的 python -m pip，也未在 PATH 或常见位置找到 pip / pip3 / uv / Poetry / Conda')
    return result


def evaluate_requirement(
    req: Dict[str, Any],
    tools_by_id: Dict[str, Dict[str, Any]],
    specs_by_id: Dict[str, ToolSpec],
    apps: Sequence[Dict[str, Any]],
    env_info: Dict[str, Any],
    ollama_result: Dict[str, Any],
    tool_entries: Sequence[Dict[str, Any]],
) -> Dict[str, Any]:
    required = bool(req.get("required", True))
    keys = list(req.get("any_tools", []))
    app_categories = set(req.get("any_apps", []))
    hint = req.get("hint", "")
    if req.get("special") == "ai_access":
        return _evaluate_ai_access(req, tool_entries, apps, env_info, ollama_result)
    if req.get("special") == "python_packaging":
        return _evaluate_python_packaging(req, tools_by_id, specs_by_id)
    auto_category = req.get("auto_tools_category")
    if auto_category:
        for entry in tool_entries:
            if entry.get("category") == auto_category and entry["id"] not in keys:
                keys.append(entry["id"])

    tool_hits = [
        tools_by_id[tool_id]
        for tool_id in keys
        if tool_id in tools_by_id and tools_by_id[tool_id].get("present")
    ]
    app_hits = [
        app for app in apps
        if app_categories and set(app.get("categories", [])) & app_categories
    ]
    current_tools = [entry for entry in tool_hits if entry.get("version_ok") is not False]
    outdated_tools = [entry for entry in tool_hits if entry.get("version_ok") is False]

    result: Dict[str, Any] = {
        "label": tr(str(req["label"])),
        "required": required,
        "status": "missing",
        "detail": "",
        "hint": tr(str(hint)),
        "purpose": tr(str(req.get("purpose", ""))),
    }
    if current_tools:
        result["status"] = "ok"
        result["detail"] = _describe_tool_hits(current_tools)
    elif app_hits:
        result["status"] = "ok"
        result["detail"] = _describe_app_hits(app_hits)
    elif outdated_tools:
        first = outdated_tools[0]
        minimum = first.get("min_version") or ""
        result["status"] = "warn"
        result["detail"] = f"{first['name']} {first.get('version') or ''}".strip() + tr('，低于建议最低版本 {0}', (minimum))
    else:
        result["status"] = "missing"
        if app_categories and keys:
            result["detail"] = tr('未在 PATH、常见安装位置或相关应用列表中找到')
        elif app_categories:
            result["detail"] = tr('已安装应用列表中未发现')
        else:
            result["detail"] = tr('未在 PATH 或常见安装位置找到')
        if not hint and keys:
            spec = specs_by_id.get(keys[0])
            hint = spec.hint if spec else ""
            result["hint"] = hint
    return result


def evaluate_profiles(
    selected_profiles: Sequence[str],
    profiles: Dict[str, Dict[str, Any]],
    tool_entries: Sequence[Dict[str, Any]],
    specs_by_id: Dict[str, ToolSpec],
    apps: Sequence[Dict[str, Any]],
    env_info: Dict[str, Any],
    ollama_result: Dict[str, Any],
) -> List[Dict[str, Any]]:
    tools_by_id = {entry["id"]: entry for entry in tool_entries}
    results: List[Dict[str, Any]] = []
    for profile_id in selected_profiles:
        profile = profiles[profile_id]
        requirements = []
        for req in profile["requirements"]:
            requirements.append(
                evaluate_requirement(
                    req, tools_by_id, specs_by_id, apps, env_info, ollama_result, tool_entries
                )
            )
        required_items = [item for item in requirements if item["required"]]
        required_total = len(required_items)
        required_passed = sum(1 for item in required_items if item["status"] == "ok")
        required_warn = sum(1 for item in required_items if item["status"] == "warn")
        required_missing = sum(1 for item in required_items if item["status"] == "missing")
        if required_missing:
            status = "not_ready"
        elif required_warn:
            status = "attention"
        else:
            status = "ready"
        results.append({
            "id": profile_id,
            "title": tr(str(profile.get("title", profile_id))),
            "summary": tr(str(profile.get("summary", ""))),
            "status": status,
            "required_total": required_total,
            "required_passed": required_passed,
            "required_warn": required_warn,
            "required_missing": required_missing,
            "requirements": requirements,
        })
    return results


def build_notes(
    system: Dict[str, Any],
    network: Dict[str, Any],
    git_info: Optional[Dict[str, Any]],
    dev_settings: Sequence[Dict[str, Any]],
    python_runtime: Dict[str, Any],
) -> List[Dict[str, str]]:
    notes: List[Dict[str, str]] = []

    def add(severity: str, text: str) -> None:
        notes.append({"severity": severity, "text": text})

    disks = system.get("disks") or []
    if disks:
        primary = disks[0]
        free_mb = primary.get("free_mb") or 0
        if free_mb < 2 * 1024:
            add("warn", tr('{0}所在磁盘剩余空间不足 2 GB，安装依赖或构建项目可能失败。', (primary['label'])))
    memory = system.get("memory") or {}
    total_mb = memory.get("total_mb")
    available_mb = memory.get("available_mb")
    if available_mb is not None and available_mb < 512:
        add("warn", tr('当前可用内存不足 512 MB，构建项目或运行本地模型可能不稳定。'))
    if total_mb is not None and total_mb < 8192:
        add("info", tr('物理内存不足 8 GB；本地大模型、容器和大型前端构建可能受限。'))
    if system.get("is_admin") is True:
        add("info", tr('当前以管理员/root 权限运行；体检本身只读，日常开发建议使用普通权限。'))
    if system.get("is_wsl"):
        add("info", tr('当前运行在 WSL 中；WSL 内的工具与 Windows 本机工具需要分别检查。'))
    if system.get("is_container"):
        add("info", tr('当前疑似运行在容器中；容器内的工具不代表宿主机环境。'))

    targets = network.get("targets") or []
    if network.get("enabled") and targets and network.get("fail_count") == len(targets):
        add("warn", tr('所有外网探测均失败：可能是离线环境、DNS 解析异常，或代理/防火墙限制；请先检查网络和代理。'))
    skew = network.get("clock_skew_seconds")
    if skew is not None and abs(skew) >= 120:
        add("warn", tr('系统时钟与网络时间相差约 {0} 秒，可能影响 HTTPS 登录、证书校验和 API 调用。', (abs(skew))))

    if git_info and git_info.get("installed"):
        if not git_info.get("user_name_set") or not git_info.get("user_email_set"):
            add("warn", tr('Git 已安装，但 user.name 或 user.email 尚未配置；首次提交前请补上。'))
        if not git_info.get("ssh_key_found"):
            add("info", tr('未在 ~/.ssh 中发现常见的 SSH 密钥；如果只用 HTTPS 访问代码仓库，可以忽略。'))

    for setting in dev_settings:
        if setting.get("status") == "warn":
            note = tr('{0}：{1}。', (setting['label']), (setting['value']))
            if setting.get("hint"):
                note += " " + setting["hint"]
            add("warn", note)

    modules = python_runtime.get("modules") or {}
    if not python_runtime.get("frozen") and modules.get("ssl") is False:
        add("warn", tr('运行脚本的 Python 缺少 ssl 模块，HTTPS 依赖安装和部分 AI 工具可能无法使用。'))
    return notes


def run_audit(
    settings: Dict[str, Any],
    specs: Sequence[ToolSpec],
    profiles: Dict[str, Dict[str, Any]],
) -> Dict[str, Any]:
    global _ACTIVE_LANG
    prev_lang = _ACTIVE_LANG
    _ACTIVE_LANG = settings.get("lang", "zh")
    started_wall = _dt.datetime.now().astimezone()
    started = time.monotonic()
    system = collect_system()
    if settings["show_identity"]:
        identity = dict(system.get("identity", {}))
        identity["redacted"] = False
        system["identity"] = identity
    else:
        system["identity"] = {"hostname": None, "username": None, "redacted": True}

    python_runtime = collect_python_runtime()
    tool_entries = collect_tools(specs)
    tools_by_id = {entry["id"]: entry for entry in tool_entries}
    specs_by_id = {spec.id: spec for spec in specs}
    applications = collect_apps()
    env_info = collect_environment()
    if settings["network"]:
        network = collect_network(settings["network_targets"], settings["network_timeout"])
    else:
        network = {
            "enabled": False,
            "targets": [],
            "ok_count": 0,
            "warn_count": 0,
            "fail_count": 0,
            "clock_skew_seconds": None,
        }
    ollama_result = collect_ollama(tools_by_id)
    dev_settings = collect_dev_settings()
    git_info = collect_git(tools_by_id)
    wsl_info = collect_wsl(tools_by_id)
    profile_results = evaluate_profiles(
        settings["selected_profiles"],
        profiles,
        tool_entries,
        specs_by_id,
        applications,
        env_info,
        ollama_result,
    )
    notes = build_notes(system, network, git_info, dev_settings, python_runtime)
    report: Dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "meta": {
            "tool": TOOL_NAME,
            "tool_version": TOOL_VERSION,
            "generated_at": started_wall.isoformat(timespec="seconds"),
            "duration_ms": int(round((time.monotonic() - started) * 1000)),
            "label": settings["label"] or None,
            "identity_redacted": not settings["show_identity"],
            "read_only": True,
            "network_checked": bool(settings["network"]),
            "lang": settings.get("lang", "zh"),
        },
        "system": system,
        "python_runtime": python_runtime,
        "dev_settings": dev_settings,
        "git": git_info,
        "wsl": wsl_info,
        "env": env_info,
        "network": network,
        "ollama": ollama_result,
        "tools": tool_entries,
        "applications": applications,
        "profiles": profile_results,
        "notes": notes,
    }
    _ACTIVE_LANG = prev_lang
    return report


# ---------------------------------------------------------------------------
# 报告辅助与 Markdown 报告
# ---------------------------------------------------------------------------
def _fmt_mb(mb: Optional[int]) -> str:
    if mb is None:
        return tr('未知')
    value = float(mb)
    if value >= 1024:
        return f"{value / 1024:.1f} GB"
    return f"{value:.0f} MB"


def _md_cell(value: Any) -> str:
    text = "" if value is None else str(value)
    text = text.replace("\r", " ").replace("\n", " ").replace("|", "\\|")
    return text.strip()


def _md_code(value: Any) -> str:
    text = _md_cell(value).replace("`", "'")
    return f"`{text}`" if text else "`-`"


def _mode_label(system: Dict[str, Any]) -> str:
    modes = []
    if system.get("is_wsl"):
        modes.append("WSL")
    if system.get("is_container"):
        modes.append(tr('容器'))
    return tr("、").join(modes) if modes else tr('本机环境（未检测到 WSL/容器标记）')


def _privilege_label(system: Dict[str, Any]) -> str:
    value = system.get("is_admin")
    if value is True:
        return tr('管理员 / root')
    if value is False:
        return tr('普通用户')
    return tr('未识别')


def _os_summary(system: Dict[str, Any]) -> str:
    os_info = system.get("os", {})
    parts = [os_info.get("name") or tr('未知系统')]
    if os_info.get("version"):
        parts.append(str(os_info["version"]))
    if os_info.get("build"):
        parts.append(f"build {os_info['build']}")
    parts.append(tr('{0} / {1} 位', (os_info.get('architecture') or tr('未知架构')), (os_info.get('bits'))))
    return " · ".join(parts)


def _tool_result_text(entry: Dict[str, Any]) -> str:
    if not entry.get("present"):
        return tr('当前平台不适用') if "平台不适用" in entry.get("note", "") else tr('未检测到')
    version = entry.get("version")
    if entry.get("version_ok") is False:
        return tr('{0}（低于建议 {1}）', (version or tr('版本未知')), (entry.get('min_version') or ''))
    return version or tr('已找到（版本未识别）')


def _tool_display_state(entry: Dict[str, Any]) -> str:
    if not entry.get("present"):
        return "missing"
    if entry.get("version_ok") is False:
        return "outdated"
    return "installed"


def _attention_items(report: Dict[str, Any]) -> List[Dict[str, str]]:
    """将未通过的适配项和系统提醒汇总成按优先级排序的列表。"""
    missing_required: List[Dict[str, str]] = []
    warn_required: List[Dict[str, str]] = []
    warn_notes: List[Dict[str, str]] = []
    optional_items: List[Dict[str, str]] = []
    info_notes: List[Dict[str, str]] = []
    for profile in report.get("profiles", []):
        for req in profile.get("requirements", []):
            if req["status"] == "ok":
                continue
            status_text = tr('缺失') if req["status"] == "missing" else tr('需确认')
            item = {
                "tone": "bad" if req["status"] == "missing" else "warn",
                "badge": (status_text + (tr('（必需）') if req["required"] else tr('（可选）'))),
                "title": f"{profile['title']} / {req['label']}",
                "detail": req.get("detail", ""),
                "hint": tr(str(req.get("hint", ""))),
            }
            if not req["required"]:
                item["tone"] = "muted"
                item["badge"] = tr('可选建议')
                optional_items.append(item)
            elif req["status"] == "missing":
                missing_required.append(item)
            else:
                warn_required.append(item)
    for note in report.get("notes", []):
        item = {
            "tone": "warn" if note.get("severity") == "warn" else "info",
            "badge": tr('需注意') if note.get("severity") == "warn" else tr('提示'),
            "title": "",
            "detail": note.get("text", ""),
            "hint": "",
        }
        if note.get("severity") == "warn":
            warn_notes.append(item)
        else:
            info_notes.append(item)
    return missing_required + warn_required + warn_notes + optional_items + info_notes


def _profile_status_counts(profile: Dict[str, Any]) -> str:
    return (
        tr('必需项 {0}/{1} 通过，需确认 {2}，缺失 {3}', (profile['required_passed']), (profile['required_total']), (profile['required_warn']), (profile['required_missing']))
    )


def render_markdown(report: Dict[str, Any]) -> str:
    global _ACTIVE_LANG
    prev_lang = _ACTIVE_LANG
    _ACTIVE_LANG = report.get("meta", {}).get("lang", _ACTIVE_LANG)
    meta = report["meta"]
    system = report["system"]
    os_info = system["os"]
    env = report["env"]
    python_runtime = report["python_runtime"]
    lines: List[str] = []

    def add(text: str = "") -> None:
        lines.append(text)

    add(tr('# 开发环境体检报告'))
    add()
    meta_bits = []
    if meta.get("label"):
        meta_bits.append(tr('标签：{0}', (_md_cell(meta['label']))))
    meta_bits.extend([
        tr('生成时间：{0}', (meta['generated_at'])),
        tr('耗时：{0} ms', (meta['duration_ms'])),
        f"env-check {meta['tool_version']}",
    ])
    add("> " + " · ".join(meta_bits))
    add(tr('> 只读检测 · 默认隐藏机器名与用户名 · 不包含 API Key、令牌或代理密码'))
    add()
    add(tr('## 总体结论'))
    add()
    add(tr('| 适配方向 | 结论 | 必需项通过 | 需确认 | 缺失 |'))
    add("|---|---|---:|---:|---:|")
    for profile in report["profiles"]:
        add(
            f"| {_md_cell(profile['title'])} | **{tr(STATUS_LABELS.get(profile['status'], profile['status']))}** "
            f"| {profile['required_passed']}/{profile['required_total']} "
            f"| {profile['required_warn']} | {profile['required_missing']} |"
        )
    add()

    add(tr('## 本机概览'))
    add()
    add(tr('| 项目 | 结果 |'))
    add("|---|---|")
    add(tr('| 操作系统 | {0} |', (_md_cell(_os_summary(system)))))
    if meta.get("identity_redacted"):
        add(tr('| 主机名 / 用户名 | 已隐藏（使用 `--show-identity` 可显示） |'))
    else:
        identity = system.get("identity", {})
        add(tr('| 主机名 | {0} |', (_md_cell(identity.get('hostname') or tr('未识别')))))
        add(tr('| 用户名 | {0} |', (_md_cell(identity.get('username') or tr('未识别')))))
    add(tr('| 权限与环境 | {0}；{1} |', (_md_cell(_privilege_label(system))), (_md_cell(_mode_label(system)))))
    cpu = system.get("cpu", {})
    add(tr('| CPU | {0}（{1} 逻辑核心） |', (_md_cell(cpu.get('model') or tr('未识别'))), (cpu.get('logical_cores') or tr('未知'))))
    memory = system.get("memory", {})
    mem_text = _fmt_mb(memory.get("total_mb"))
    if memory.get("available_mb") is not None:
        mem_text += tr('（可用 {0}）', (_fmt_mb(memory['available_mb'])))
    add(tr('| 内存 | {0} |', (mem_text)))
    if system.get("disks"):
        disk_parts = []
        for disk in system["disks"]:
            disk_parts.append(
                tr('{0}：可用 {1} / {2}', (disk['label']), (_fmt_mb(disk['free_mb'])), (_fmt_mb(disk['total_mb'])))
                + (tr('（已用 {0}%）', (disk['used_percent'])) if disk.get("used_percent") is not None else "")
            )
        add(tr('| 磁盘 | {0} |', (_md_cell(tr('；').join(disk_parts)))))
    else:
        add(tr('| 磁盘 | 未读取 |'))
    if system.get("gpus"):
        gpu_parts = []
        for gpu in system["gpus"]:
            gpu_text = gpu["name"]
            if gpu.get("memory_mb"):
                gpu_text += f" {gpu['memory_mb']} MB"
            gpu_parts.append(gpu_text)
        add(f"| GPU | {_md_cell(tr('；').join(gpu_parts))} |")
    else:
        add(tr('| GPU | 未检测到 NVIDIA GPU / nvidia-smi（不代表没有集成显卡） |'))
    add(tr('| Shell / 终端 | {0} / {1} |', (_md_cell(system.get('shell', tr('未识别')))), (_md_cell(system.get('terminal', tr('未识别'))))))
    add(tr('| 语言环境 | {0} · 编码 {1} |', (_md_cell(system.get('locale', tr('未识别')))), (_md_cell(system.get('encoding', tr('未知'))))))
    add(tr('| 时区 | {0} |', (_md_cell(system.get('timezone', tr('未识别'))))))
    py_label = tr('打包运行时（内嵌 Python）') if python_runtime.get("frozen") else tr('脚本 Python')
    add(
        tr('| {0} | {1} {2}（{3}） |', (py_label), (_md_cell(python_runtime['implementation'])), (_md_cell(python_runtime['version'])), (_md_cell(python_runtime.get('executable', tr(tr('未知位置'))))))
    )
    add()

    add(tr('## 系统提醒'))
    add()
    if report.get("notes"):
        for note in report["notes"]:
            label = tr('需注意') if note.get("severity") == "warn" else tr('提示')
            add(tr('- **{0}**：{1}', (label), (note.get('text', ''))))
    else:
        add(tr('没有额外的系统级提醒。'))
    add()

    add(tr('## 适配检查'))
    add()
    for profile in report["profiles"]:
        status_label = tr(STATUS_LABELS.get(profile["status"], profile["status"]))
        add(f"### {_md_cell(profile['title'])} — {status_label}")
        add()
        if profile.get("summary"):
            add(_md_cell(profile["summary"]))
            add()
        add(f"**{_profile_status_counts(profile)}**")
        add()
        add(tr('| 检查项 | 类型 | 结果 | 详情 |'))
        add("|---|---|---|---|")
        for req in profile["requirements"]:
            add(
                f"| {_md_cell(req['label'])} | {tr('必需') if req['required'] else tr('可选')} "
                f"| {tr(STATUS_LABELS.get(req['status'], req['status']))} | {_md_cell(req.get('detail', ''))} |"
            )
        hints = [
            req for req in profile["requirements"]
            if req["status"] != "ok" and req.get("hint")
        ]
        if hints:
            add()
            add(tr('**处理建议**'))
            add()
            for req in hints:
                kind = tr('必需') if req["required"] else tr('可选')
                add(
                    tr('- **{0}**（{1}，{2}）：{3}', (_md_cell(req['label'])), (kind), (tr(STATUS_LABELS.get(req['status'], req['status']))), (_md_cell(req['hint'])))
                )
        add()

    network = report["network"]
    add(tr('## 网络连通性'))
    add()
    if not network.get("enabled"):
        add(tr('已通过 `--no-network` 或配置关闭外网探测，本次没有发起外网连通性请求。'))
    elif not network.get("targets"):
        add(tr('没有配置网络探测目标。'))
    else:
        add(
            tr('正常 {0} 项，HTTP 异常 {1} 项，连接失败 {2} 项，共 {3} 项。', (network['ok_count']), (network['warn_count']), (network['fail_count']), (len(network['targets'])))
        )
        add()
        add(tr('| 目标 | 地址 | 结果 | HTTP | 延迟 | 说明 |'))
        add("|---|---|---|---:|---:|---|")
        for target in network["targets"]:
            status_text = tr('正常') if target["status"] == "ok" else tr('可访问但报错') if target["status"] == "warn" else tr('失败')
            latency = f"{target['latency_ms']} ms" if target.get("latency_ms") is not None else "-"
            add(
                f"| {_md_cell(target['label'])} | {_md_cell(target['url'])} | {status_text} "
                f"| {target.get('http_status') if target.get('http_status') is not None else '-'} "
                f"| {latency} | {_md_cell(target.get('detail', ''))} |"
            )
        add()
        skew = network.get("clock_skew_seconds")
        if skew is None:
            add(tr('系统时间偏差：未能从响应头估算。'))
        else:
            add(tr('系统时间偏差：约 {0} 秒（来自响应头 Date，仅供参考）。', format((skew), '+d')))
        add(tr('探测只发送 HEAD 或极小 Range GET，不下载页面内容；不等同于浏览器实测。'))
    add()

    add(tr('### 代理与镜像'))
    add()
    if env.get("proxies"):
        proxy_text = tr("、").join(f"`{item['name']}={item['value']}`" for item in env["proxies"])
        add(tr('- 代理环境变量：{0}', (proxy_text)))
    else:
        add(tr('- 代理环境变量：未检测到。'))
    sys_proxy = env.get("windows_system_proxy")
    if sys_proxy is not None:
        if sys_proxy.get("enabled") is True:
            servers = tr("；").join(sys_proxy.get("servers") or []) or tr('已启用（未读到服务器）')
            add(tr('- Windows 系统代理：已启用（{0}）', (servers)) + (tr('；另配置了 PAC') if sys_proxy.get("pac_configured") else ""))
        elif sys_proxy.get("enabled") is False:
            add(tr('- Windows 系统代理：未启用') + (tr('；但配置了 PAC') if sys_proxy.get("pac_configured") else ""))
        else:
            add(tr('- Windows 系统代理：未读取或配置状态未知') + (tr('；检测到 PAC 配置') if sys_proxy.get("pac_configured") else ""))
    if env.get("package_mirrors"):
        add()
        add(tr('| 镜像变量 | 值（已脱敏） |'))
        add("|---|---|")
        for item in env["package_mirrors"]:
            add(f"| {_md_code(item['name'])} | {_md_cell(item['value'])} |")
    else:
        add(tr('- 包管理镜像环境变量：未检测到。'))
    if env.get("custom_endpoints"):
        add()
        add(tr('| 自定义端点变量 | 值（已脱敏） |'))
        add("|---|---|")
        for item in env["custom_endpoints"]:
            add(f"| {_md_code(item['name'])} | {_md_cell(item['value'])} |")
    path = env.get("path", {})
    add()
    add(
        tr('- PATH：{0} 个条目，重复 {1} 个，不存在的目录 {2} 个。', (path.get('entry_count', 0)), (path.get('duplicate_count', 0)), (path.get('missing_directory_count', 0)))
    )
    add(
        tr('- 当前激活的虚拟环境：venv {0}，Conda {1}。', (tr('是') if env.get('active_venv') else tr('否')), (tr('是') if env.get('active_conda') else tr('否')))
    )
    add()

    add(tr('## AI 与本地模型'))
    add()
    keys = env.get("ai_keys", {})
    configured = keys.get("configured", [])
    if configured:
        key_text = tr("、").join(tr('`{0}`（{1}）', (item['name']), (item['vendor'])) for item in configured)
        add(tr('- 已配置的 AI API Key 环境变量：{0}', (key_text)))
    else:
        add(tr('- 已配置的 AI API Key 环境变量：未检测到。'))
    add(tr('- 共检查 {0} 个常见变量名。{1}', (keys.get('checked_count', 0)), (keys.get('note', ''))))
    ollama = report.get("ollama", {})
    add(
        tr('- Ollama：CLI {0}；本地服务 {1}；模型 {2} 个。', (tr('已找到') if ollama.get('installed') else tr('未找到')), (tr('在线') if ollama.get('service_status') == 'ok' else tr('未检测到')), (ollama.get('model_count', 0)))
    )
    if ollama.get("models"):
        model_names = tr("、").join("`" + _md_cell(name).replace("`", "'") + "`" for name in ollama["models"])
        add(tr('- 已下载模型：{0}', (model_names)))
    if ollama.get("note"):
        add(tr('- 说明：{0}', (ollama['note'])))
    add()

    tools = report.get("tools", [])
    present_count = sum(1 for tool in tools if tool.get("present"))
    add(tr('## 工具清单'))
    add()
    add(tr('已发现 **{0} / {1}** 个候选工具。', (present_count), (len(tools))))
    add()
    add(tr('| 工具 | 类别 | 结果 | 最低建议 | 位置 / 备注 |'))
    add("|---|---|---|---|---|")
    for tool in tools:
        location = tool.get("path") or ""
        note = tool.get("note") or ""
        if not tool.get("present") and note == "未在 PATH 或常见安装位置找到":
            note = ""
        extra = tr("；").join(part for part in (location, note) if part)
        add(
            f"| {_md_cell(tool['name'])} (`{tool['id']}`) | {_md_cell(tr(CATEGORY_LABELS.get(tool['category'], tool['category'])))} "
            f"| {_md_cell(_tool_result_text(tool))} | {_md_cell(tool.get('min_version') or '-')} | {_md_cell(extra)} |"
        )
    add()

    add(tr('## 相关已安装应用'))
    add()
    if report.get("applications"):
        add(tr('| 应用 | 版本 | 相关类别 |'))
        add("|---|---|---|")
        for app in report["applications"]:
            cats = tr("、").join(tr(CATEGORY_LABELS.get(cat, cat)) for cat in app.get("categories", []))
            add(f"| {_md_cell(app['name'])} | {_md_cell(app.get('version') or '-')} | {_md_cell(cats)} |")
        add()
        add(tr('只列出名称与开发工具有关的软件，不采集完整软件清单。'))
    else:
        add(tr('未发现匹配的已安装应用。'))
    add()

    add(tr('## 其他检查'))
    add()
    git_info = report.get("git")
    if git_info and git_info.get("installed"):
        add("### Git")
        add()
        add(tr('- user.name：{0}；user.email：{1}。', (tr(tr('已配置')) if git_info.get('user_name_set') else tr(tr('未配置'))), (tr(tr('已配置')) if git_info.get('user_email_set') else tr(tr('未配置')))))
        add(tr('- core.autocrlf：{0}；init.defaultBranch：{1}。', (git_info.get('core_autocrlf')), (git_info.get('default_branch'))))
        add(tr('- 常见 SSH 密钥：{0}（{1} 种）。', (tr('检测到') if git_info.get('ssh_key_found') else tr('未检测到')), (git_info.get('ssh_key_types', 0))))
        add()
    elif git_info is not None:
        add("### Git")
        add()
        add(tr('未安装 Git，或 Git 不在 PATH 中。'))
        add()
    if report.get("dev_settings"):
        add(tr('### Windows 开发设置'))
        add()
        add(tr('| 设置 | 当前值 | 状态 |'))
        add("|---|---|---|")
        for setting in report["dev_settings"]:
            add(f"| {_md_cell(setting['label'])} | {_md_cell(setting['value'])} | {tr(STATUS_LABELS.get(setting['status'], setting['status']))} |")
        add()
        for setting in report["dev_settings"]:
            if setting.get("status") in ("warn", "info") and setting.get("hint"):
                add(tr('- **{0}**：{1}', (_md_cell(setting['label'])), (_md_cell(setting['hint']))))
        add()
    if report.get("wsl") is not None:
        wsl = report["wsl"]
        add("### WSL")
        add()
        if wsl.get("installed"):
            distros = tr("、").join(_md_cell(name) for name in (wsl.get("distros") or [])) or tr('未检测到已安装发行版')
            add(tr('- WSL 已检测到；发行版：{0}。', (distros)))
        else:
            add(tr('- WSL 未安装或组件未启用。'))
        if wsl.get("note"):
            add(tr('- 说明：{0}', (wsl['note'])))
        add()
    py_section_title = tr('打包运行时（内嵌 Python）') if python_runtime.get("frozen") else tr('Python 运行环境（脚本解释器）')
    add(f"### {py_section_title}")
    add()
    add(tr('- 版本：{0} {1}；OpenSSL：{2}。', (python_runtime['implementation']), (python_runtime['version']), (python_runtime.get('openssl') or tr('未知'))))
    add(tr('- 说明：{0}', (python_runtime.get('note', ''))))
    module_parts = []
    for module, available in python_runtime.get("modules", {}).items():
        module_parts.append(f"{module}:{tr('可用') if available else tr('不可用')}")
    add(tr('- 模块：{0}。', (tr('；').join(module_parts))))
    ca = python_runtime.get("ca_bundle", {})
    ca_text = tr('默认 CA：文件 {0}；目录 {1}', (tr('存在') if ca.get('file') else tr('未找到')), (tr('存在') if ca.get('directory') else tr('未找到')))
    if ca.get("loaded_ca_count") is not None:
        ca_text += tr('；已加载 CA 证书 {0} 个', (ca['loaded_ca_count']))
    add(tr('- {0}。', (ca_text)))
    add()
    add("---")
    add()
    add(
        tr('由 {0} {1} 生成。检测为只读；唯一主动访问外部网络的行为是可关闭的连通性探测，另有对本机 127.0.0.1:11434 的 Ollama 查询。', (meta['tool']), (meta['tool_version']))
    )
    if meta.get("identity_redacted"):
        add(tr('报告默认隐藏主机名与用户名；如分享给他人或 AI，仍建议先预览内容。'))
    add()
    _ACTIVE_LANG = prev_lang
    return "\n".join(lines)


HTML_STYLE = r"""
:root {
  color-scheme: light;
  --bg: #f3f5f8; --surface: #ffffff; --ink: #142033; --muted: #657186;
  --line: #e3e8ef; --brand: #1456d9; --ok: #0f7b52; --ok-bg: #e9f8f0;
  --warn: #9a5b00; --warn-bg: #fff4da; --bad: #b42318; --bad-bg: #fdecea;
  --info: #355d8f; --info-bg: #eaf2ff;
  --mono: ui-monospace, SFMono-Regular, Consolas, "Liberation Mono", monospace;
  --sans: -apple-system, BlinkMacSystemFont, "Segoe UI", "Microsoft YaHei", "PingFang SC", "Noto Sans CJK SC", sans-serif;
}
* { box-sizing: border-box; }
html { scroll-behavior: smooth; }
body {
  margin: 0; font-family: var(--sans); color: var(--ink); line-height: 1.62; font-size: 15px;
  -webkit-font-smoothing: antialiased;
  background:
    radial-gradient(1100px 460px at -10% -10%, #dce8ff 0, transparent 60%),
    radial-gradient(900px 380px at 110% 0%, #e1f5ec 0, transparent 55%), var(--bg);
}
.page { max-width: 1180px; margin: 0 auto; padding: 30px 22px 56px; }
.hero {
  position: relative; overflow: hidden; color: #fff; border-radius: 28px; padding: 38px 40px 34px;
  background: linear-gradient(130deg, #0b1f3e 0%, #11376f 60%, #155e75 100%);
  box-shadow: 0 24px 55px rgba(15, 42, 83, .22);
}
.hero:before {
  content: ""; position: absolute; width: 420px; height: 420px; right: -130px; top: -190px;
  border-radius: 50%; pointer-events: none;
  background: radial-gradient(circle at 35% 35%, rgba(255,255,255,.28), rgba(255,255,255,0) 64%);
}
.hero:after {
  content: ""; position: absolute; width: 320px; height: 320px; left: 35%; bottom: -240px;
  border-radius: 50%; border: 1px solid rgba(255,255,255,.15); pointer-events: none;
}
.eyebrow { font-family: var(--mono); font-size: 11px; letter-spacing: .18em; text-transform: uppercase; color: #a8c6ff; font-weight: 600; }
.hero h1 { margin: 10px 0 8px; font-size: clamp(30px, 4vw, 44px); line-height: 1.18; letter-spacing: -.02em; font-weight: 800; }
.hero .lead { margin: 0; max-width: 700px; color: #d5e3fa; font-size: 16px; }
.hero-meta { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 24px; position: relative; z-index: 1; }
.chip { display: inline-flex; align-items: center; padding: 5px 11px; border-radius: 999px; font-size: 12px; color: #eff5ff; border: 1px solid rgba(255,255,255,.16); background: rgba(255,255,255,.11); }
.profile-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(260px, 1fr)); gap: 16px; margin-top: 22px; }
.profile-card { --tone: var(--ok); --tone-bg: var(--ok-bg); position: relative; overflow: hidden; padding: 22px 22px 20px; border: 1px solid var(--line); border-radius: 20px; background: var(--surface); box-shadow: 0 10px 28px rgba(26,50,84,.06); }
.profile-card:before { content: ""; position: absolute; left: 0; top: 0; right: 0; height: 4px; background: var(--tone); }
.profile-card[data-tone="warn"] { --tone: #b7791f; --tone-bg: var(--warn-bg); }
.profile-card[data-tone="bad"] { --tone: var(--bad); --tone-bg: var(--bad-bg); }
.profile-head { display: flex; justify-content: space-between; align-items: center; gap: 10px; margin-bottom: 9px; }
.kicker { font-family: var(--mono); font-size: 10px; letter-spacing: .12em; color: var(--muted); text-transform: uppercase; }
.badge { display: inline-flex; align-items: center; border-radius: 999px; padding: 3px 10px; font-size: 12px; font-weight: 700; line-height: 1.6; white-space: nowrap; background: var(--tone-bg); color: var(--tone); }
.profile-card h2 { font-size: 22px; margin: 0 0 4px; }
.profile-card p { margin: 0; color: var(--muted); font-size: 13.5px; }
.profile-score { display: flex; align-items: baseline; gap: 7px; margin-top: 18px; }
.profile-score strong { font-size: 32px; line-height: 1; letter-spacing: -.03em; }
.profile-score span { color: var(--muted); font-size: 12.5px; }
.meter { height: 7px; border-radius: 999px; background: #edf1f6; overflow: hidden; margin: 11px 0 9px; }
.meter > span { display: block; height: 100%; border-radius: inherit; background: var(--tone); }
.panel { background: var(--surface); border: 1px solid var(--line); border-radius: 22px; padding: 26px 28px; margin-top: 22px; box-shadow: 0 10px 28px rgba(26,50,84,.045); }
.panel h2 { margin: 0 0 4px; font-size: 21px; }
.panel .panel-lead { margin: 0 0 17px; color: var(--muted); font-size: 13px; }
.panel h3 { margin: 24px 0 9px; font-size: 16px; }
.panel h3:first-of-type { margin-top: 10px; }
.attention-list { list-style: none; padding: 0; margin: 15px 0 0; display: grid; gap: 9px; }
details.more { margin-top: 12px; border: 1px solid var(--line); border-radius: 13px; padding: 0 14px; background: #fbfcfe; }
details.more summary { cursor: pointer; padding: 11px 0; font-weight: 650; color: #44536a; font-size: 13px; }
details.more[open] summary { border-bottom: 1px solid var(--line); margin-bottom: 10px; }
details.more .attention-list { margin: 0 0 12px; }
.attention-item { display: grid; grid-template-columns: max-content 1fr; gap: 5px 12px; align-items: start; padding: 12px 14px; border-radius: 13px; border: 1px solid #eceff4; background: #fbfcfe; }
.attention-item .badge { background: var(--info-bg); color: var(--info); }
.attention-item[data-tone="bad"] .badge { background: var(--bad-bg); color: var(--bad); }
.attention-item[data-tone="warn"] .badge { background: var(--warn-bg); color: var(--warn); }
.attention-item[data-tone="muted"] .badge { background: #f1f4f8; color: #526174; }
.attention-item .item-main { min-width: 0; }
.attention-item .item-title { font-weight: 700; font-size: 13.5px; }
.attention-item .item-detail { color: var(--muted); font-size: 13px; overflow-wrap: anywhere; }
.attention-item .item-hint { margin-top: 3px; color: var(--info); font-size: 12.5px; overflow-wrap: anywhere; }
.empty-ok { padding: 15px 17px; border-radius: 13px; background: var(--ok-bg); color: var(--ok); font-weight: 600; margin-top: 12px; }
.fact-grid { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 11px; margin-top: 14px; }
.fact { background: #f8fafc; border: 1px solid #edf1f6; border-radius: 13px; padding: 12px 14px; min-width: 0; }
.fact .label { display: block; font-family: var(--mono); color: var(--muted); font-size: 10.5px; letter-spacing: .08em; text-transform: uppercase; margin-bottom: 3px; }
.fact .value { font-size: 13.5px; font-weight: 650; overflow-wrap: anywhere; line-height: 1.5; }
.fact.wide { grid-column: span 2; }
.resources { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 16px; margin-top: 17px; }
.resource { border: 1px solid var(--line); border-radius: 14px; padding: 14px 16px; }
.resource .row { display: flex; justify-content: space-between; gap: 15px; font-size: 13px; margin-bottom: 7px; }
.resource .row span:last-child { color: var(--muted); }
.usage { height: 8px; border-radius: 999px; background: #edf1f6; overflow: hidden; }
.usage > span { display: block; height: 100%; border-radius: inherit; background: linear-gradient(90deg, #2a6bea, #5e99ff); }
.usage.warn > span { background: linear-gradient(90deg, #d49221, #edb74c); }
.table-wrap { overflow-x: auto; margin: 12px 0 3px; border: 1px solid var(--line); border-radius: 13px; }
table { border-collapse: collapse; width: 100%; font-size: 13px; }
th { text-align: left; background: #f7f9fc; color: #526174; font-weight: 650; font-size: 11.5px; padding: 10px 13px; white-space: nowrap; border-bottom: 1px solid var(--line); }
td { padding: 10px 13px; border-bottom: 1px solid #eef2f6; vertical-align: top; overflow-wrap: anywhere; }
tbody tr:last-child td { border-bottom: none; }
td.num, th.num { text-align: right; white-space: nowrap; }
.mono { font-family: var(--mono); font-size: 12px; }
.subtle { color: var(--muted); font-size: 12px; }
.profile-block { margin-top: 22px; }
.profile-block-head { display: flex; align-items: center; gap: 9px; flex-wrap: wrap; }
.profile-block-head h3 { margin: 0; }
.kv { display: grid; grid-template-columns: 170px 1fr; border: 1px solid var(--line); border-radius: 13px; overflow: hidden; margin-top: 11px; }
.kv > div { padding: 9px 13px; border-bottom: 1px solid #eef2f6; font-size: 13px; overflow-wrap: anywhere; }
.kv > div:nth-last-child(-n+2) { border-bottom: none; }
.kv > div:nth-child(odd) { background: #f8fafc; color: var(--muted); font-weight: 600; }
.pill-row { display: flex; flex-wrap: wrap; gap: 7px; margin-top: 8px; }
.pill { font-family: var(--mono); background: #f2f5fa; border: 1px solid #e4eaf2; padding: 3px 9px; border-radius: 8px; font-size: 12px; overflow-wrap: anywhere; }
.pill.ok { background: var(--ok-bg); border-color: #ccebdc; color: #116341; }
.toolbar { display: flex; flex-wrap: wrap; align-items: center; gap: 9px; margin: 15px 0 10px; }
.filters { display: flex; flex-wrap: wrap; gap: 6px; }
.filter-btn { border: 1px solid #dfe6ef; background: #fff; color: #536176; border-radius: 9px; padding: 6px 11px; font: inherit; font-size: 12.5px; cursor: pointer; }
.filter-btn:hover { border-color: #aabedb; }
.filter-btn.active { background: #12386e; border-color: #12386e; color: #fff; }
.search { flex: 1 1 180px; min-width: 150px; max-width: 270px; border: 1px solid #dfe6ef; border-radius: 9px; padding: 7px 10px; font: inherit; font-size: 12.5px; color: var(--ink); background: #fff; }
.search:focus, .filter-btn:focus-visible { outline: 2px solid #80a8f5; outline-offset: 1px; }
.toolbar-count { margin-left: auto; color: var(--muted); font-size: 12px; white-space: nowrap; }
.tag { display: inline-block; padding: 1px 7px; border-radius: 6px; font-size: 11px; font-weight: 650; white-space: nowrap; background: var(--info-bg); color: var(--info); }
.tag.ok { color: var(--ok); background: var(--ok-bg); }
.tag.warn { color: #8a5600; background: var(--warn-bg); }
.tag.bad { color: #a52a1e; background: var(--bad-bg); }
.tag.muted { color: #526174; background: #f1f4f8; }
.tool-version { font-weight: 650; }
.tool-meta { color: var(--muted); font-size: 11.5px; margin-top: 2px; }
footer { margin-top: 26px; padding: 0 8px; color: var(--muted); font-size: 12px; }
footer p { margin: 5px 0; }
.notice { padding: 13px 15px; border-radius: 12px; background: #f8fafc; border: 1px solid var(--line); color: var(--muted); font-size: 13px; margin-top: 12px; }
.notice.good { background: var(--ok-bg); border-color: #d2eddf; color: #116341; }
@media (max-width: 900px) {
  .fact-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .profile-grid { grid-template-columns: 1fr; }
  .resources { grid-template-columns: 1fr; }
}
@media (max-width: 620px) {
  .page { padding: 16px 12px 36px; }
  .hero { padding: 27px 22px; border-radius: 22px; }
  .panel { padding: 20px 16px; border-radius: 18px; }
  .kv { grid-template-columns: 120px 1fr; }
  .attention-item { grid-template-columns: 1fr; }
  .attention-item .badge { justify-self: start; }
  .toolbar-count { margin-left: 0; width: 100%; }
}
@media print {
  body { background: #fff; }
  .page { max-width: none; padding: 0; }
  .hero { box-shadow: none; }
  .panel, .profile-card { box-shadow: none; break-inside: avoid; }
  .toolbar { display: none; }
  #toolTable tbody tr[hidden] { display: table-row !important; }
}
"""

HTML_SCRIPT = '\n(function () {\n  var rows = Array.prototype.slice.call(document.querySelectorAll("#toolTable tbody tr"));\n  if (!rows.length) { return; }\n  var buttons = Array.prototype.slice.call(document.querySelectorAll(".filter-btn"));\n  var search = document.getElementById("toolSearch");\n  var count = document.getElementById("toolCount");\n  var current = "installed";\n  function applyFilter() {\n    var query = search ? search.value.trim().toLowerCase() : "";\n    var shown = 0;\n    rows.forEach(function (row) {\n      var state = row.getAttribute("data-state");\n      var inState = current === "all" || (current === "installed" ? state !== "missing" : state === current);\n      var inQuery = !query || row.getAttribute("data-search").indexOf(query) !== -1;\n      var visible = inState && inQuery;\n      row.hidden = !visible;\n      if (visible) { shown += 1; }\n    });\n    if (count) { count.textContent = "显示 " + shown + " / " + rows.length + " 项"; }\n  }\n  buttons.forEach(function (button) {\n    button.addEventListener("click", function () {\n      current = button.getAttribute("data-filter");\n      buttons.forEach(function (other) { other.classList.toggle("active", other === button); });\n      applyFilter();\n    });\n  });\n  if (search) { search.addEventListener("input", applyFilter); }\n  applyFilter();\n})();\n'


def render_html(report: Dict[str, Any]) -> str:
    global _ACTIVE_LANG
    prev_lang = _ACTIVE_LANG
    _ACTIVE_LANG = report.get("meta", {}).get("lang", _ACTIVE_LANG)
    meta = report["meta"]
    system = report["system"]
    env = report["env"]
    python_runtime = report["python_runtime"]
    network = report["network"]
    labels = {k: tr(v) for k, v in STATUS_LABELS.items()}
    parts: List[str] = []

    def esc(value: Any) -> str:
        return html.escape("" if value is None else str(value), quote=True)

    def tag(text: Any, kind: str) -> str:
        return f'<span class="tag {kind}">{esc(text)}</span>'

    def add(text: str = "") -> None:
        parts.append(text)

    title = tr('开发环境体检报告')
    if meta.get("label"):
        title = f"{meta['label']} · {title}"
    lang_attr = 'en' if _ACTIVE_LANG == 'en' else 'zh-CN'
    add(f'<!doctype html>\n<html lang="{lang_attr}">\n<head>\n<meta charset="utf-8">\n')
    add('<meta name="viewport" content="width=device-width, initial-scale=1">\n')
    add(f"<title>{esc(title)}</title>\n")
    add("<style>" + HTML_STYLE + "</style>\n</head>\n<body>\n<div class=\"page\">\n")

    # Hero ------------------------------------------------------------------
    add('<header class="hero">')
    add('<div class="eyebrow">ENVIRONMENT CHECKUP</div>')
    add(tr('<h1>开发环境体检报告</h1>'))
    add(tr('<p class="lead">面向网页开发、程序开发与 AI 协作的本机环境快照。只读检测，默认脱敏，结果可随报告带走。</p>'))
    add('<div class="hero-meta">')
    if meta.get("label"):
        add(tr('<span class="chip">标签 · {0}</span>', (esc(meta['label']))))
    add(tr('<span class="chip">生成于 {0}</span>', (esc(meta['generated_at']))))
    add(tr('<span class="chip">耗时 {0} ms</span>', (esc(meta['duration_ms']))))
    add(f'<span class="chip">env-check {esc(meta["tool_version"])}</span>')
    add(tr('<span class="chip">只读 · 默认脱敏</span>'))
    add("</div></header>")

    # Profile cards ---------------------------------------------------------
    tone_map = {"ready": "ok", "attention": "warn", "not_ready": "bad"}
    add(tr('<section class="profile-grid" aria-label="适配方向结论">'))
    for profile in report["profiles"]:
        tone = tone_map.get(profile["status"], "warn")
        total = profile.get("required_total") or 0
        passed = profile.get("required_passed") or 0
        percent = int(round((passed / total) * 100)) if total else 100
        note = tr('需确认 {0} 项 · 缺失 {1} 项', (profile['required_warn']), (profile['required_missing'])) if (profile["required_warn"] or profile["required_missing"]) else tr('必需项全部满足，可直接开始工作。')
        add(f'<article class="profile-card" data-tone="{tone}">')
        add(tr('<div class="profile-head"><span class="kicker">适配方向</span>'))
        add(f'<span class="badge">{esc(labels.get(profile["status"], profile["status"]))}</span></div>')
        add(f"<h2>{esc(profile['title'])}</h2>")
        add(f"<p>{esc(profile.get('summary', ''))}</p>")
        add(tr('<div class="profile-score"><strong>{0}</strong><span>/ {1} 项必需检查通过</span></div>', (passed), (total)))
        add(f'<div class="meter" aria-hidden="true"><span style="width:{percent}%"></span></div>')
        add(f'<p class="subtle">{esc(note)}</p>')
        add("</article>")
    add("</section>")

    # Attention -------------------------------------------------------------
    attention = _attention_items(report)
    add(tr('<section class="panel" id="attention"><h2>需要关注</h2>'))
    add(tr('<p class="panel-lead">把真正影响开工的事项放在前面；可选建议和一般提示排在最后。</p>'))

    def attention_list_html(items: List[Dict[str, str]]) -> str:
        out = ['<ul class="attention-list">']
        for item in items:
            out.append(f'<li class="attention-item" data-tone="{esc(item["tone"])}">')
            out.append(f'<span class="badge">{esc(item["badge"])}</span>')
            out.append('<div class="item-main">')
            if item.get("title"):
                out.append(f'<div class="item-title">{esc(item["title"])}</div>')
            out.append(f'<div class="item-detail">{esc(item.get("detail", ""))}</div>')
            if item.get("hint"):
                out.append(f'<div class="item-hint">{esc(item["hint"])}</div>')
            out.append("</div></li>")
        out.append("</ul>")
        return "".join(out)

    if attention:
        primary_items = [item for item in attention if item["tone"] not in ("muted", "info")]
        secondary_items = [item for item in attention if item["tone"] in ("muted", "info")]
        if primary_items:
            add(attention_list_html(primary_items))
        elif secondary_items:
            add(tr('<div class="empty-ok">必需项全部满足，没有需要处理的问题；下方还有可选建议与提示。</div>'))
        if secondary_items:
            add(tr('<details class="more"><summary>可选建议与一般提示（{0} 项）</summary>', (len(secondary_items))))
            add(attention_list_html(secondary_items))
            add("</details>")
    else:
        add(tr('<div class="empty-ok">没有发现需要处理的事项，当前环境可以直接开始工作。</div>'))
    add("</section>")

    # Overview --------------------------------------------------------------
    identity = system.get("identity", {})
    if meta.get("identity_redacted"):
        identity_text = tr('已隐藏（加 --show-identity 可显示）')
    else:
        identity_text = f"{identity.get('hostname') or tr('未识别')} / {identity.get('username') or tr('未识别')}"
    cpu = system.get("cpu", {})
    memory = system.get("memory", {})
    facts: List[Tuple[str, str, bool]] = [
        (tr('操作系统'), _os_summary(system), True),
        (tr('主机名 / 用户名'), identity_text, True),
        (tr('权限 / 运行环境'), f"{_privilege_label(system)} · {_mode_label(system)}", True),
        (tr('打包运行时（内嵌 Python）') if python_runtime.get("frozen") else tr('脚本 Python'), f"{python_runtime['implementation']} {python_runtime['version']} · {python_runtime.get('executable', '')}", True),
        ("CPU", tr('{0} · {1} 逻辑核心', (cpu.get('model') or tr('未识别')), (cpu.get('logical_cores') or tr('未知'))), True),
        (tr('内存'), tr('共 {0} · 可用 {1}', (_fmt_mb(memory.get('total_mb'))), (_fmt_mb(memory.get('available_mb')))), True),
    ]
    if system.get("gpus"):
        gpu_parts = []
        for gpu in system["gpus"]:
            text = str(gpu["name"])
            if gpu.get("memory_mb"):
                text += f" · {gpu['memory_mb']} MB"
            gpu_parts.append(text)
        facts.append(("GPU", tr("；").join(gpu_parts), True))
    facts.extend([
        (tr('Shell / 终端'), f"{system.get('shell', tr('未识别'))} / {system.get('terminal', tr('未识别'))}", False),
        (tr('语言 / 编码'), f"{system.get('locale', tr('未识别'))} · {system.get('encoding', tr('未知'))}", False),
        (tr('时区'), str(system.get("timezone", tr('未识别'))), False),
    ])
    add(tr('<section class="panel" id="overview"><h2>本机概览</h2>'))
    add(tr('<p class="panel-lead">系统身份、硬件与当前会话事实。</p>'))
    add('<div class="fact-grid">')
    for label, value, wide in facts:
        add(f'<div class="fact{" wide" if wide else ""}"><span class="label">{esc(label)}</span><span class="value">{esc(value)}</span></div>')
    add("</div>")
    resource_html: List[str] = []
    if memory.get("total_mb"):
        total = memory["total_mb"]
        available = memory.get("available_mb")
        if available is not None and total:
            used_pct = max(0.0, min(100.0, (total - available) / total * 100))
            usage_class = "usage warn" if used_pct >= 90 else "usage"
            resource_html.append(
                tr('<div class="resource"><div class="row"><strong>内存</strong><span>可用 {0} / 共 {1} · 已用 {2}%</span></div><div class="{3}"><span style="width:{4}%"></span></div></div>', (_fmt_mb(available)), (_fmt_mb(total)), format((used_pct), '.1f'), (usage_class), format((used_pct), '.1f'))
            )
    for disk in system.get("disks") or []:
        used_pct = disk.get("used_percent")
        if used_pct is None and disk.get("total_mb"):
            used_pct = (disk["total_mb"] - disk["free_mb"]) / disk["total_mb"] * 100
        used_pct = float(used_pct if used_pct is not None else 0.0)
        usage_class = "usage warn" if used_pct >= 90 or disk["free_mb"] < 2048 else "usage"
        resource_html.append(
            tr('<div class="resource"><div class="row"><strong>{0}磁盘</strong><span>可用 {1} / {2} · 已用 {3}%</span></div><div class="{4}"><span style="width:{5}%"></span></div></div>', (esc(disk['label'])), (_fmt_mb(disk['free_mb'])), (_fmt_mb(disk['total_mb'])), format((used_pct), '.1f'), (usage_class), format((min(100.0, max(0.0, used_pct))), '.1f'))
        )
    if resource_html:
        add('<div class="resources">' + "".join(resource_html) + "</div>")
    add("</section>")

    # Profile details -------------------------------------------------------
    add(tr('<section class="panel" id="checks"><h2>适配检查明细</h2>'))
    add(tr('<p class="panel-lead">每项按“任一满足即可”判定；刚过最低建议版本会标出提醒。</p>'))
    for profile in report["profiles"]:
        tone = tone_map.get(profile["status"], "warn")
        add('<div class="profile-block">')
        add('<div class="profile-block-head">')
        add(f"<h3>{esc(profile['title'])}</h3>")
        add(tag(labels.get(profile["status"], profile["status"]), tone))
        add("</div>")
        add(f'<p class="subtle">{esc(profile.get("summary", ""))} · {esc(_profile_status_counts(profile))}</p>')
        add(tr('<div class="table-wrap"><table><thead><tr><th>检查项</th><th>类型</th><th>结果</th><th>详情</th></tr></thead><tbody>'))
        for req in profile["requirements"]:
            req_kind = "ok" if req["status"] == "ok" else "warn" if req["status"] == "warn" else ("bad" if req["required"] else "muted")
            purpose = f'<div class="subtle">{esc(req["purpose"])}</div>' if req.get("purpose") else ""
            hint = ""
            if req["status"] != "ok" and req.get("hint"):
                hint = f'<div class="item-hint">{esc(req["hint"])}</div>'
            add("<tr>")
            add(f"<td><strong>{esc(req['label'])}</strong>{purpose}</td>")
            add(f"<td>{tr('必需') if req['required'] else tr('可选')}</td>")
            add(f"<td>{tag(labels.get(req['status'], req['status']), req_kind)}</td>")
            add(f"<td>{esc(req.get('detail', ''))}{hint}</td>")
            add("</tr>")
        add("</tbody></table></div></div>")
    add("</section>")

    # Network ---------------------------------------------------------------
    add(tr('<section class="panel" id="network"><h2>网络与镜像</h2>'))
    if not network.get("enabled"):
        add(tr('<div class="notice">已关闭外网探测（<code>--no-network</code> 或配置项），本次没有发起外网连通性请求。本地 Ollama 查询不属于外网探测。</div>'))
    elif not network.get("targets"):
        add(tr('<div class="notice">没有配置网络探测目标。</div>'))
    else:
        add(tr('<p class="panel-lead">正常 {0} 项 · HTTP 异常 {1} 项 · 连接失败 {2} 项，共 {3} 项。</p>', (network['ok_count']), (network['warn_count']), (network['fail_count']), (len(network['targets']))))
        add(tr('<div class="table-wrap"><table><thead><tr><th>目标</th><th>地址</th><th>结果</th><th class="num">HTTP</th><th class="num">延迟</th><th>说明</th></tr></thead><tbody>'))
        for target in network["targets"]:
            if target["status"] == "ok":
                status_text, kind = tr('正常'), "ok"
            elif target["status"] == "warn":
                status_text, kind = tr('服务报错'), "warn"
            else:
                status_text, kind = tr('失败'), "bad"
            http_code = target.get("http_status")
            latency = f"{target['latency_ms']} ms" if target.get("latency_ms") is not None else "—"
            add(
                f"<tr><td><strong>{esc(target['label'])}</strong></td><td class=\"mono\">{esc(target['url'])}</td>"
                f"<td>{tag(status_text, kind)}</td><td class=\"num\">{esc(http_code if http_code is not None else '—')}</td>"
                f"<td class=\"num\">{esc(latency)}</td><td>{esc(target.get('detail', ''))}</td></tr>"
            )
        add("</tbody></table></div>")
        skew = network.get("clock_skew_seconds")
        if skew is None:
            add(tr('<p class="subtle">系统时间偏差未能从响应头估算；探测只发送 HEAD 或极小 Range GET，不等同于浏览器实测。</p>'))
        else:
            add(tr('<p class="subtle">响应头估算的系统时间偏差约 <strong>{0} 秒</strong>（仅供参考，建议大于 120 秒时校准系统时间）；探测只发送 HEAD 或极小 Range GET，不等同于浏览器实测。</p>', format((skew), '+d')))
    add(tr('<h3>代理</h3>'))
    if env.get("proxies"):
        add('<div class="pill-row">' + "".join(f'<span class="pill">{esc(item["name"])}={esc(item["value"])}</span>' for item in env["proxies"]) + "</div>")
    else:
        add(tr('<p class="subtle">未检测到 HTTP_PROXY / HTTPS_PROXY / ALL_PROXY / NO_PROXY 环境变量。</p>'))
    sys_proxy = env.get("windows_system_proxy")
    if sys_proxy is not None:
        if sys_proxy.get("enabled") is True:
            servers = tr("；").join(sys_proxy.get("servers") or []) or tr('状态已启用，但未读到服务器')
            add(tr('<div class="notice">Windows 系统代理：<strong>已启用</strong> · {0}', (esc(servers))) + (tr(' · 另配置了 PAC') if sys_proxy.get("pac_configured") else "") + "</div>")
        elif sys_proxy.get("enabled") is False:
            add(tr('<div class="notice">Windows 系统代理：<strong>未启用</strong>') + (tr(' · 但检测到 PAC 配置') if sys_proxy.get("pac_configured") else "") + "</div>")
        else:
            add(tr('<div class="notice">Windows 系统代理：状态未读取') + (tr(' · 检测到 PAC 配置') if sys_proxy.get("pac_configured") else "") + "</div>")
    add(tr('<h3>包管理器镜像与自定义端点</h3>'))
    env_rows: List[Tuple[str, str, str]] = []
    for item in env.get("package_mirrors", []):
        env_rows.append((tr('镜像'), item["name"], item["value"]))
    for item in env.get("custom_endpoints", []):
        env_rows.append((tr('自定义端点'), item["name"], item["value"]))
    if env_rows:
        add(tr('<div class="table-wrap"><table><thead><tr><th>类型</th><th>变量</th><th>值（已脱敏）</th></tr></thead><tbody>'))
        for kind_text, name, value in env_rows:
            add(f'<tr><td>{esc(kind_text)}</td><td class="mono">{esc(name)}</td><td class="mono">{esc(value)}</td></tr>')
        add("</tbody></table></div>")
    else:
        add(tr('<p class="subtle">未检测到 NPM_CONFIG_REGISTRY、PIP_INDEX_URL、UV_*、GOPROXY 或自定义 AI 端点等环境变量；各工具将使用自身配置或官方默认源。</p>'))
    path = env.get("path", {})
    add(
        tr('<p class="subtle">PATH：{0} 个条目，重复 {1} 个，不存在的目录 {2} 个。当前激活 venv：{3}；Conda：{4}。</p>', (path.get('entry_count', 0)), (path.get('duplicate_count', 0)), (path.get('missing_directory_count', 0)), (tr('是') if env.get('active_venv') else tr('否')), (tr('是') if env.get('active_conda') else tr('否')))
    )
    add("</section>")

    # AI --------------------------------------------------------------------
    add(tr('<section class="panel" id="ai"><h2>AI 与本地模型</h2>'))
    add(tr('<p class="panel-lead">这里只判断环境变量是否存在且非空，不读取变量值，也不验证额度与有效性；订阅登录状态无法自动验证。</p>'))
    keys = env.get("ai_keys", {})
    configured = keys.get("configured", [])
    if configured:
        add('<div class="pill-row">' + "".join(f'<span class="pill ok">{esc(item["vendor"])} · {esc(item["name"])}</span>' for item in configured) + "</div>")
    else:
        add(tr('<div class="notice">未检测到常见 AI API Key 环境变量。如果通过桌面客户端或 CLI 的订阅账号登录，请在该工具内手动确认可用。</div>'))
    add(tr('<p class="subtle">共检查 {0} 个常见变量名。{1}</p>', (keys.get('checked_count', 0)), (esc(keys.get('note', '')))))
    ollama = report.get("ollama", {})
    ollama_cli = tag(tr('CLI 已找到'), "ok") if ollama.get("installed") else tag(tr('CLI 未找到'), "muted")
    service_ok = ollama.get("service_status") == "ok"
    ollama_service = tag(tr('服务在线'), "ok") if service_ok else tag(tr('本地服务未检测到'), "muted")
    add(tr('<div class="pill-row">{0}{1}<span class="pill">模型 {2} 个</span></div>', (ollama_cli), (ollama_service), (ollama.get('model_count', 0))))
    if ollama.get("models"):
        add('<div class="pill-row">' + "".join(f'<span class="pill">{esc(name)}</span>' for name in ollama["models"]) + "</div>")
    if ollama.get("note"):
        add(f'<p class="subtle">{esc(ollama["note"])}</p>')
    add("</section>")

    # Tool inventory --------------------------------------------------------
    tools = report.get("tools", [])
    present_count = sum(1 for tool in tools if tool.get("present"))
    outdated_count = sum(1 for tool in tools if tool.get("version_ok") is False)
    missing_count = len(tools) - present_count
    add(tr('<section class="panel" id="tools"><h2>工具清单</h2>'))
    add(tr('<p class="panel-lead">共 {0} 个候选工具，已发现 {1} 个。默认只显示已安装项，可切换筛选或搜索未安装工具。</p>', (len(tools)), (present_count)))
    add('<div class="toolbar">')
    add(tr('<div class="filters" role="group" aria-label="按安装状态筛选">'))
    add(tr('<button type="button" class="filter-btn active" data-filter="installed">已安装 {0}</button>', (present_count)))
    add(tr('<button type="button" class="filter-btn" data-filter="outdated">版本提醒 {0}</button>', (outdated_count)))
    add(tr('<button type="button" class="filter-btn" data-filter="missing">未安装 {0}</button>', (missing_count)))
    add(tr('<button type="button" class="filter-btn" data-filter="all">全部 {0}</button>', (len(tools))))
    add("</div>")
    add(tr('<input id="toolSearch" class="search" type="search" placeholder="搜索工具名称、id 或分类…" aria-label="搜索工具">'))
    add(tr('<span id="toolCount" class="toolbar-count">显示 {0} / {1} 项</span>', (present_count), (len(tools))))
    add("</div>")
    add(tr('<div class="table-wrap"><table id="toolTable"><thead><tr><th>工具</th><th>分类</th><th>版本 / 状态</th><th>建议最低</th><th>位置 / 备注</th></tr></thead><tbody>'))
    for tool in tools:
        state = _tool_display_state(tool)
        present = bool(tool.get("present"))
        if not present:
            version_text = "—"
            state_tag = tag(tr('平台不适用') if "平台不适用" in tool.get("note", "") else tr('未检测到'), "muted")
        elif tool.get("version_ok") is False:
            version_text = str(tool.get("version") or tr('版本未知'))
            state_tag = tag(tr('低于建议 {0}', (tool.get('min_version') or '')).strip(), "warn")
        else:
            version_text = str(tool.get("version") or tr('已找到'))
            state_tag = tag(tr('版本未知') if not tool.get("version") else tr('已找到'), "ok" if tool.get("version") else "muted")
        meta_bits = []
        if tool.get("note"):
            meta_bits.append(str(tool["note"]))
        meta_html = f'<div class="tool-meta">{esc(" · ".join(meta_bits))}</div>' if meta_bits else ""
        location = tool.get("path") or "—"
        search_text = " ".join([
            str(tool.get("name", "")), str(tool.get("id", "")),
            str(tr(CATEGORY_LABELS.get(tool.get("category"), tool.get("category", "")))),
            str(tool.get("version") or ""),
        ]).lower()
        add(f'<tr data-state="{state}" data-search="{esc(search_text)}">')
        add(f"<td><strong>{esc(tool['name'])}</strong><div class=\"tool-meta mono\">{esc(tool['id'])}</div></td>")
        add(f"<td>{esc(tr(CATEGORY_LABELS.get(tool['category'], tool['category'])))}</td>")
        add(f'<td><span class="tool-version">{esc(version_text)}</span><div style="margin-top:3px">{state_tag}</div></td>')
        add(f'<td class="mono">{esc(tool.get("min_version") or "—")}</td>')
        add(f'<td>{esc(location)}{meta_html}</td>')
        add("</tr>")
    add("</tbody></table></div>")
    add("</section>")

    # Applications ----------------------------------------------------------
    add(tr('<section class="panel" id="apps"><h2>相关已安装应用</h2>'))
    add(tr('<p class="panel-lead">只保留名称与开发工具相关的软件，不采集完整软件清单。</p>'))
    if report.get("applications"):
        add(tr('<div class="table-wrap"><table><thead><tr><th>应用</th><th>版本</th><th>相关类别</th></tr></thead><tbody>'))
        for app in report["applications"]:
            cats = tr("、").join(tr(CATEGORY_LABELS.get(cat, cat)) for cat in app.get("categories", []))
            add(f'<tr><td><strong>{esc(app["name"])}</strong></td><td>{esc(app.get("version") or "—")}</td><td>{esc(cats)}</td></tr>')
        add("</tbody></table></div>")
    else:
        add(tr('<div class="notice">未发现匹配的已安装应用；仍可根据工具清单与 PATH 判断。</div>'))
    add("</section>")

    # System & details ------------------------------------------------------
    add(tr('<section class="panel" id="details"><h2>系统与开发设置</h2>'))
    add(tr('<p class="panel-lead">脚本运行环境、Git、WSL 以及 Windows 上与开发直接相关的开关。</p>'))
    add(tr('<h3>Python 运行环境（脚本解释器）</h3>') if not python_runtime.get("frozen") else tr('<h3>打包运行时（内嵌 Python）</h3>'))
    add('<div class="kv">')
    add(tr('<div>版本</div><div>{0} {1} · OpenSSL {2}</div>', (esc(python_runtime['implementation'])), (esc(python_runtime['version'])), (esc(python_runtime.get('openssl') or tr('未知')))))
    add(tr('<div>路径</div><div class="mono">{0}</div>', (esc(python_runtime.get('executable', '')))))
    modules = python_runtime.get("modules", {})
    if python_runtime.get("frozen"):
        module_html = " ".join(tag(module if available else module + tr('（未内嵌打包）'), "ok" if available else "muted") for module, available in modules.items())
        add(tr('<div>内嵌运行库</div><div>{0}</div>', (module_html)))
    else:
        module_html = " ".join(tag(module if available else module + tr(' 不可用'), "ok" if available else "muted") for module, available in modules.items())
        add(tr('<div>标准库模块</div><div>{0}</div>', (module_html)))
    ca = python_runtime.get("ca_bundle", {})
    ca_html = tr('文件：{0} · 目录：{1}', (tr('存在') if ca.get('file') else tr('未找到')), (tr('存在') if ca.get('directory') else tr('未找到')))
    if ca.get("loaded_ca_count") is not None:
        ca_html += tr(' · 已加载 CA 证书 {0} 个', (ca['loaded_ca_count']))
    add(tr('<div>默认 CA</div><div>{0}</div>', (ca_html)))
    add(tr('<div>说明</div><div>{0}</div>', (esc(python_runtime.get('note', '')))))
    add("</div>")

    add("<h3>Git</h3>")
    git_info = report.get("git")
    if git_info and git_info.get("installed"):
        add('<div class="kv">')
        add(tr('<div>user.name / user.email</div><div>user.name：{0} · user.email：{1}</div>', (tr(tr('已配置')) if git_info.get('user_name_set') else tr(tr('未配置'))), (tr(tr('已配置')) if git_info.get('user_email_set') else tr(tr('未配置')))))
        add(f'<div>core.autocrlf</div><div>{esc(git_info.get("core_autocrlf"))}</div>')
        add(f'<div>init.defaultBranch</div><div>{esc(git_info.get("default_branch"))}</div>')
        add(tr('<div>常见 SSH 密钥</div><div>{0}</div>', (tr('检测到 ') + str(git_info.get('ssh_key_types', 0)) + tr(' 种') if git_info.get('ssh_key_found') else tr('未检测到'))))
        add(tr('<div>说明</div><div>{0}</div>', (esc(git_info.get('note', '')))))
        add("</div>")
    else:
        add(tr('<div class="notice">未安装 Git，或 Git 不在 PATH 中。</div>'))

    if report.get("dev_settings"):
        add(tr('<h3>Windows 开发设置</h3>'))
        add(tr('<div class="table-wrap"><table><thead><tr><th>设置</th><th>当前值</th><th>状态</th><th>说明</th></tr></thead><tbody>'))
        for setting in report["dev_settings"]:
            kind = "warn" if setting["status"] == "warn" else "ok" if setting["status"] == "ok" else "muted"
            add(
                f'<tr><td><strong>{esc(setting["label"])}</strong></td><td>{esc(setting["value"])}</td>'
                f'<td>{tag(labels.get(setting["status"], setting["status"]), kind)}</td><td>{esc(setting.get("hint", ""))}</td></tr>'
            )
        add("</tbody></table></div>")
    if report.get("wsl") is not None:
        wsl = report["wsl"]
        add("<h3>WSL</h3>")
        if wsl.get("installed"):
            add(tag(tr('已检测到 WSL'), "ok"))
            distros = wsl.get("distros") or []
            if distros:
                add('<div class="pill-row">' + "".join(f'<span class="pill">{esc(name)}</span>' for name in distros) + "</div>")
            else:
                add(tr('<p class="subtle">未检测到已安装发行版。</p>'))
        else:
            add(tag(tr('WSL 未安装或组件未启用'), "muted"))
        if wsl.get("note"):
            add(f'<p class="subtle">{esc(wsl["note"])}</p>')
    add("</section>")

    # Footer ----------------------------------------------------------------
    add('<footer>')
    add(
        tr('<p>由 {0} {1} 在本机以只读方式生成。主动网络行为只有可关闭的连通性探测，以及对本机 127.0.0.1:11434 的 Ollama 查询。</p>', (esc(meta['tool'])), (esc(meta['tool_version'])))
    )
    add(tr('<p>默认隐藏主机名与用户名；API Key、令牌和代理密码不会写入报告。分享前仍建议自己先预览内容。</p>'))
    add("</footer>")
    add("</div>\n<script>" + tr(HTML_SCRIPT) + "</script>\n</body>\n</html>\n")
    _ACTIVE_LANG = prev_lang
    return "".join(parts)


# ---------------------------------------------------------------------------
# 写入报告与命令行入口
# ---------------------------------------------------------------------------
REPORT_FILENAMES = {
    "json": "env-report.json",
    "md": "env-report.md",
    "html": "env-report.html",
}
REPORT_LABELS = {"json": "JSON", "md": "Markdown", "html": "HTML"}


def write_reports(report: Dict[str, Any], settings: Dict[str, Any]) -> Dict[str, Path]:
    formats = settings["formats"]
    rendered: Dict[str, str] = {}
    if "json" in formats:
        rendered["json"] = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    if "md" in formats:
        rendered["md"] = render_markdown(report)
    if "html" in formats:
        rendered["html"] = render_html(report)

    output_dir: Path = settings["output_dir"]
    output_dir.mkdir(parents=True, exist_ok=True)
    if not output_dir.is_dir():
        raise OSError(tr('输出路径不是目录：{0}', (output_dir)))
    paths: Dict[str, Path] = {}
    for fmt in formats:
        target = output_dir / REPORT_FILENAMES[fmt]
        temp_target = output_dir / (target.name + ".tmp")
        try:
            with open(temp_target, "w", encoding="utf-8", newline="\n") as handle:
                handle.write(rendered[fmt])
            os.replace(temp_target, target)
        finally:
            try:
                if temp_target.exists():
                    temp_target.unlink()
            except OSError:
                pass
        paths[fmt] = target
    return paths


def _console_report_path(path: Path) -> str:
    """控制台里尽量显示相对路径，避免回显含用户名的完整主目录路径。"""
    try:
        resolved = path.resolve()
        relative = os.path.relpath(str(resolved), os.getcwd())
        if relative != ".." and not relative.startswith(".." + os.sep) and not relative.startswith("../"):
            return relative
        return shorten_path(str(resolved))
    except (OSError, ValueError):
        return shorten_path(str(path))


def print_summary(report: Dict[str, Any], paths: Dict[str, Path], verbose: bool = False) -> None:
    meta = report["meta"]
    system = report["system"]
    network = report["network"]
    width = 74
    print("=" * width)
    print(tr('   环境体检  {0} {1}', (TOOL_NAME), (TOOL_VERSION)) + (tr('    标签：{0}', (meta['label'])) if meta.get("label") else ""))
    print("=" * width)
    print(tr('系统  {0}', (_os_summary(system))))
    print(tr('身份  {0} | {1}', (_privilege_label(system)), (_mode_label(system))))
    cpu = system.get("cpu", {})
    memory = system.get("memory", {})
    mem_text = tr('内存 {0}', (_fmt_mb(memory.get('total_mb'))))
    if memory.get("available_mb") is not None:
        mem_text += tr('（可用 {0}）', (_fmt_mb(memory['available_mb'])))
    disk_text = tr('磁盘 未知')
    if system.get("disks"):
        first = system["disks"][0]
        disk_text = tr('{0}可用 {1}', (first['label']), (_fmt_mb(first['free_mb'])))
    print(tr('资源  CPU {0} 逻辑核心 | {1} | {2}', (cpu.get('logical_cores') or tr('未知')), (mem_text), (disk_text)))
    if not network.get("enabled"):
        print(tr('网络  外网探测已跳过（本地 Ollama 仍检测）'))
    elif not network.get("targets"):
        print(tr('网络  未配置探测目标'))
    else:
        print(
            tr('网络  正常 {0} 项 · 服务报错 {1} 项 · 连接失败 {2} 项（共 {3} 项）', (network['ok_count']), (network['warn_count']), (network['fail_count']), (len(network['targets'])))
        )
    print("-" * width)
    print(tr('适配结论'))
    for profile in report["profiles"]:
        status_label = tr(STATUS_LABELS.get(profile["status"], profile["status"]))
        line = tr('  [{0}] {1}：必需项 {2}/{3} 通过', (status_label), (profile['title']), (profile['required_passed']), (profile['required_total']))
        if profile["required_warn"]:
            line += tr('，需确认 {0}', (profile['required_warn']))
        if profile["required_missing"]:
            line += tr('，缺失 {0}', (profile['required_missing']))
        print(line)

    required_issues = []
    optional_issues = []
    for profile in report["profiles"]:
        for req in profile["requirements"]:
            if req["status"] == "ok":
                continue
            line = tr('  [{0}] {1} / {2}：{3}', (tr(STATUS_LABELS.get(req['status'], req['status']))), (profile['title']), (req['label']), (req.get('detail', '')))
            if req["required"]:
                required_issues.append(line)
            else:
                optional_issues.append(line)
    if required_issues:
        print(tr('待处理（必需项）'))
        for line in required_issues:
            print(line)
    if verbose and optional_issues:
        print(tr('可选建议'))
        for line in optional_issues:
            print(line)
    warn_notes = [note for note in report.get("notes", []) if note.get("severity") == "warn"]
    if warn_notes:
        print(tr('系统提醒'))
        for note in warn_notes:
            print(f"  - {note['text']}")
    if verbose:
        print(tr('已发现的工具'))
        found = [tool for tool in report.get("tools", []) if tool.get("present")]
        grouped: Dict[str, List[str]] = {}
        for tool in found:
            label = tr(CATEGORY_LABELS.get(tool["category"], tool["category"]))
            text = tool["name"] + (f" {tool['version']}" if tool.get("version") else "")
            if tool.get("version_ok") is False:
                text += tr('（低于建议 {0}）', (tool.get('min_version')))
            grouped.setdefault(label, []).append(text)
        for label, names in grouped.items():
            print(tr('  {0}：{1}', (label), (tr('、').join(names))))
    print("-" * width)
    print(tr('报告文件'))
    for fmt in ("html", "md", "json"):
        if fmt in paths:
            print(f"  {REPORT_LABELS[fmt]:8s} {_console_report_path(paths[fmt])}")
    print(tr('建议把 Markdown 或 JSON 交给 AI 助手；HTML 可直接用浏览器打开。'))


def main(argv: Optional[Sequence[str]] = None) -> int:
    global _ACTIVE_LANG
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace")
        except (AttributeError, ValueError):
            pass

    prev_lang = _ACTIVE_LANG
    raw_cli = list(argv) if argv is not None else list(sys.argv[1:])
    early_lang = "zh"
    for i, item in enumerate(raw_cli):
        if item == "--lang" and i + 1 < len(raw_cli):
            early_lang = raw_cli[i + 1]
        elif item.startswith("--lang="):
            early_lang = item.split("=", 1)[1]
    _ACTIVE_LANG = early_lang if early_lang in ("zh", "en") else "zh"
    parser = build_parser()
    args = parser.parse_args(argv)
    _ACTIVE_LANG = getattr(args, "lang", None) or early_lang
    try:
        try:
            specs = build_tool_specs()
            profiles = build_profiles(specs)
            settings, specs, profiles = apply_config(args, specs, profiles)
            _ACTIVE_LANG = settings["lang"]
        except ConfigError as exc:
            print(tr('配置错误：{0}', (exc)), file=sys.stderr)
            return 3
        except Exception as exc:
            print(tr('配置处理失败：{0}', (short_error(exc))), file=sys.stderr)
            if os.environ.get("ENV_CHECK_DEBUG"):
                traceback.print_exc()
            return 3

        print(tr('正在检测环境，请稍候...'), flush=True)
        try:
            report = run_audit(settings, specs, profiles)
        except KeyboardInterrupt:
            print(tr('\n已取消。'), file=sys.stderr)
            return 130
        except Exception as exc:
            print(tr('检测失败：{0}', (short_error(exc))), file=sys.stderr)
            if os.environ.get("ENV_CHECK_DEBUG"):
                traceback.print_exc()
            return 1

        try:
            paths = write_reports(report, settings)
        except OSError as exc:
            print(tr('无法写入报告：{0}', (short_error(exc))), file=sys.stderr)
            print(tr('请用 --output-dir 指定一个可写目录后重试。'), file=sys.stderr)
            if os.environ.get("ENV_CHECK_DEBUG"):
                traceback.print_exc()
            return 4
        except Exception as exc:
            print(tr('生成报告失败：{0}', (short_error(exc))), file=sys.stderr)
            if os.environ.get("ENV_CHECK_DEBUG"):
                traceback.print_exc()
            return 1

        print()
        print_summary(report, paths, verbose=settings["verbose"])
        exit_code = 0
        if settings["fail_on_unready"]:
            if any(profile["status"] != "ready" for profile in report["profiles"]):
                exit_code = 2

        # 双击 exe / 脚本（未传任何参数）时，默认当作交互式桌面运行：自动用浏览器打开 HTML，
        # 并在交互式终端末尾等待回车，避免控制台窗口一闪而过。命令行带参或管道调用不受影响。
        raw_args = list(argv) if argv is not None else sys.argv[1:]
        bare_invocation = not raw_args
        should_open_html = bool(args.open_report or (bare_invocation and not args.no_pause))
        if should_open_html:
            html_path = paths.get("html")
            if html_path:
                try:
                    if webbrowser.open(Path(html_path).resolve().as_uri()):
                        print(tr('已在默认浏览器中打开报告：{0}', (_console_report_path(html_path))))
                    else:
                        print(tr('未能自动唤起浏览器，请手动打开上方 HTML 报告文件。'))
                except Exception as exc:
                    print(tr('自动打开浏览器失败（不影响报告文件）：{0}', (short_error(exc))))

        if bare_invocation and not args.no_pause:
            try:
                interactive = bool(sys.stdin.isatty() and sys.stdout.isatty())
            except Exception:
                interactive = False
            if interactive:
                try:
                    input(tr('\n体检完成。按回车键关闭本窗口...'))
                except (EOFError, KeyboardInterrupt):
                    pass

        return exit_code
    finally:
        _ACTIVE_LANG = prev_lang


if __name__ == "__main__":
    sys.exit(main())
