#!/usr/bin/env python3
"""Simplified-Chinese localisation layer for claude-seo generated reports.

Used by scripts/google_report.py when CLAUDE_SEO_REPORT_LANG starts with "zh"
(the DSH bundle sets it in dsh/index.mjs). Model-written report prose becomes
Chinese through the DSH skill preamble; this module localises the fixed
report-generator UI labels in HTML, the PDF rendered from that HTML, and the
XLSX workbook labels/sheet names. Machine data, URLs, code and identifiers are
left untouched.
"""
from __future__ import annotations

import html as _html
import re
from typing import Any

EXACT: dict[str, str] = {
    # Cover / title page
    "Full SEO & AI Search Audit": "全面 SEO 与 AI 搜索审计",
    "Comprehensive SEO Audit & Remediation Plan": "综合 SEO 审计与修复计划",
    "Table of Contents": "目录",
    "Executive Takeaway": "核心结论",
    "SEO Health Score": "SEO 健康总分",
    "Strong Foundation": "基础扎实",
    "Good": "良好",
    "Needs Work": "需改进",
    "Poor": "较差",
    "Excellent": "优秀",
    "Fair": "一般",
    "Total Clicks": "总点击量",
    "Impressions": "展示次数",
    "Pages Crawled": "已抓取页数",
    "Keyword Targets": "关键词目标",
    "Fix Kit Files": "修复文件数",
    "High / Critical": "高 / 严重",
    "SEO Audit Report": "SEO 审计报告",
    "Google SEO Report": "Google SEO 报告",
    "Full Audit": "完整审计",
    "Confidential": "机密",
    # Chart / category short labels
    "Technical": "技术",
    "Content": "内容",
    "On-Page": "页面",
    "Schema": "Schema",
    "CWV": "CWV",
    "AI Search": "AI 搜索",
    "Images": "图片",
    # Severity / status filters
    "All": "全部",
    "All Categories": "全部分类",
    "Critical": "严重",
    "High": "高",
    "Medium": "中",
    "Low": "低",
    "Info": "提示",
    "Good ": "良好",
    # Workbench toolbar
    "Copy Remaining as Markdown": "复制剩余项为 Markdown",
    "Dark / Light": "深色 / 浅色",
    "Print / Save PDF": "打印 / 保存 PDF",
    "Copy Snippet": "复制代码片段",
    "Mark resolved": "标记为已解决",
    "Search findings...": "搜索问题…",
    "Search findings": "搜索问题",
    "Filter findings by severity": "按严重程度筛选问题",
    "Filter by category": "按分类筛选",
    "Report Workbench Controls": "报告工作台控件",
    # Sections (headings are matched with an optional numeric prefix)
    "Executive Summary": "执行摘要",
    "Audit Categories": "审计分类",
    "Visual Proof & Above-the-Fold Captures": "视觉证据与首屏截图",
    "Core Web Vitals & Performance": "核心网页指标与性能",
    "Search Console Performance": "Search Console 表现",
    "Indexation Status": "索引状态",
    "Keyword Opportunities": "关键词机会",
    "People Also Ask & Question Queries": "用户还问与问题类查询",
    "Competitive Snapshot & Content Gaps": "竞品快照与内容差距",
    "AI Search, Visibility & Entity Integrity": "AI 搜索、可见性与实体完整性",
    "Supplementary Findings": "补充发现",
    "Ready-to-Paste Fix Kit": "即用修复包",
    "Action Plan": "行动计划",
    "30-Day Recheck Schedule": "30 天复查计划",
    "Scope, Sources & Data Limitations": "范围、来源与数据限制",
    "Category Score Breakdown": "分类得分明细",
    "Effort vs. Impact Prioritization Quadrant": "投入与影响优先级四象限",
    "Technical SEO": "技术 SEO",
    "Content Quality": "内容质量",
    "On-Page SEO": "页面 SEO",
    "Schema / Structured Data": "Schema / 结构化数据",
    "Performance (CWV)": "性能（CWV）",
    "AI Search Readiness": "AI 搜索就绪度",
    "Core Web Vitals Trends (25-week)": "核心网页指标趋势（25 周）",
    "Key Metrics": "关键指标",
    "Issues": "问题",
    "What Works": "已做对的方面",
    "Findings": "问题发现",
    "Findings by Severity": "按严重程度分类的问题",
    "Key Metrics, Critical Issues & Quick Wins": "关键指标、关键问题与速赢项",
    "Desktop & Mobile Visual Gallery": "桌面端与移动端视觉图库",
    "Lighthouse Scores & Lab Metrics": "Lighthouse 得分与实验室指标",
    "CrUX Field Data & Trends": "CrUX 实测数据与趋势",
    "Failed Audits & Opportunities": "未通过项与优化机会",
    "Key Metrics & Top Queries": "关键指标与热门查询",
    "Position Analysis & Quick Wins": "排名分析与速赢项",
    "Index Coverage & Per-URL Results": "索引覆盖率与逐 URL 结果",
    "Clustered Keyword Priorities": "关键词聚类优先级",
    "Question Coverage Matrix": "问题覆盖矩阵",
    "Competitor Comparison Snapshot": "竞品对比快照",
    "Content Gap Matrix": "内容差距矩阵",
    "AI Search & Agentic Readiness": "AI 搜索与智能体就绪度",
    "Search & Entity Grounding Check (WebSearch Proxy)": "搜索与实体锚定检查（WebSearch 代理）",
    "Off-Site Entity & Fact Consistency": "站外实体与事实一致性",
    "Backlinks & Authority": "外链与权威度",
    "Search Experience Optimization (SXO)": "搜索体验优化（SXO）",
    "Visual Mobile": "移动端视觉",
    "Implementation Snippets": "实施代码片段",
    "Phased Roadmap": "分阶段路线图",
    "Verification Milestones": "验证里程碑",
    "Priority Actions": "优先行动",
    "Methodology": "方法论",
    "Audit Methodology": "审计方法",
    # Table headers
    "Category": "分类",
    "Score": "得分",
    "Weight": "权重",
    "Weight (%)": "权重 (%)",
    "Weighted Pts": "加权得分",
    "Status": "状态",
    "Findings Count": "问题数",
    "What Works Count": "优点数",
    "Title": "标题",
    "Severity": "严重程度",
    "Description": "描述",
    "Recommendation": "建议",
    "Effort": "投入",
    "Impact": "影响",
    "Keyword": "关键词",
    "Cluster": "聚类",
    "Intent": "搜索意图",
    "Difficulty": "难度",
    "Opportunity": "机会",
    "Current Ranking": "当前排名",
    "Recommended Action": "建议行动",
    "Question": "问题",
    "Funnel Stage": "漏斗阶段",
    "Answered on Site": "站内是否回答",
    "Target URL / Format": "目标 URL / 格式",
    "Source Type": "来源类型",
    "Dimension": "维度",
    "Your Site": "你的站点",
    "Winner": "胜出方",
    "Topic / Gap": "主题 / 差距",
    "Intent / Stage": "意图 / 阶段",
    "Competitor Coverage": "竞品覆盖",
    "Site Status / Gap Type": "本站状态 / 差距类型",
    "Priority": "优先级",
    "Recommended Content": "建议内容",
    "Why It Matters": "重要性",
    "AI Crawler / Policy": "AI 爬虫 / 策略",
    "Query": "查询",
    "Appeared": "是否出现",
    "Cited Sources": "引用来源",
    "Factual Errors": "事实错误",
    "Platform": "平台",
    "URL / Handle": "URL / 账号",
    "Notes": "备注",
    "Fact / Attribute": "事实 / 属性",
    "On-Site Claim": "站内声明",
    "Conflicting Claim": "冲突声明",
    "Source / Action": "来源 / 行动",
    "Check / Metric": "检查项 / 指标",
    "Baseline": "基线",
    "Target": "目标",
    "Verification Method": "验证方法",
    "Due": "截止时间",
    "Data Source": "数据来源",
    "Status / Coverage": "状态 / 覆盖",
    "Affected URLs": "受影响的 URL",
    "Count": "数量",
    "From": "从",
    "To": "到",
    "Value": "值",
    "Metric": "指标",
    "Page": "页面",
    "Phase": "阶段",
    "Owner": "负责人",
    "Check": "检查项",
    "Expected": "预期",
    "Actual": "实际",
    "Details": "详情",
    # XLSX summary labels
    "Domain": "域名",
    "Report Type": "报告类型",
    "Generated": "生成时间",
    "Client": "客户",
    "Audit Date": "审计日期",
    "Type": "类型",
    "Category / Dimension": "分类 / 维度",
    "Business Type": "业务类型",
    "Target URL": "目标 URL",
    "Format": "格式",
    "Item / Query / Platform": "项目 / 查询 / 平台",
    "Status / Appeared": "状态 / 是否出现",
    "Domain Cited": "引用域名",
    "URL / Cited Sources": "URL / 引用来源",
    "Notes / Errors": "备注 / 错误",
    "Target / File": "目标 / 文件",
    "Type / Format": "类型 / 格式",
    "Has Placeholders": "含占位符",
    "Unconfirmed Facts": "未确认事实",
    "Timeframe": "时间范围",
    "Action Item": "行动项",
    "Owner / Effort": "负责人 / 投入",
    "Check / Query": "检查项 / 查询",
    "Method / Assistant": "方法 / 助手",
    "Source / Area": "来源 / 领域",
    "Status / Detail": "状态 / 详情",
}

SHEET_NAMES: dict[str, str] = {
    "Summary": "摘要",
    "Score Breakdown": "得分明细",
    "Findings": "问题清单",
    "Keyword Opportunities": "关键词机会",
    "PAA & Questions": "PAA 与问题",
    "Competitors": "竞品",
    "Content Gaps": "内容差距",
    "AI Visibility & Entity": "AI 可见性与实体",
    "Fix Kit": "修复包",
    "Action Plan": "行动计划",
    "Recheck": "复查计划",
    "Limitations": "限制说明",
    "Backlinks": "外链",
    "Sitemap": "Sitemap",
    "Methodology": "方法论",
}

_NUM_HEADING = re.compile(r"^(\d+(?:\.\d+)*)(\.?)\s+(.+)$")

_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"^Audited\s+(.+)$"), r"审计日期：\1"),
    (re.compile(r"^Recheck:\s*(.+)$"), r"复查：\1"),
    (re.compile(r"^Prepared by\s+(.+)$"), r"制作：\1"),
    (re.compile(r"^Prepared for\s+(.+)$"), r"客户：\1"),
    (re.compile(r"^(\d+) of (\d+) fixes checked$"), r"已检查 \1/\2 项修复"),
    (re.compile(r"^(\d+) Pages Crawled$"), r"已抓取 \1 页"),
    (re.compile(r"^(\d+) Keyword Targets$"), r"\1 个关键词目标"),
    (re.compile(r"^(\d+) Fix Kit Files$"), r"\1 个修复文件"),
    (re.compile(r"^Figure\s+(\d+):\s*(.*)$"), r"图 \1：\2"),
    (re.compile(r"^(\d+)\s*C\s*/\s*(\d+)\s*H\s+High\s*/\s*Critical$"), r"\1 严重 / \2 高"),
    (re.compile(r"\|\s*Recheck:\s*"), "｜复查："),
]

_MONTHS = {
    "January": 1, "February": 2, "March": 3, "April": 4, "May": 5, "June": 6,
    "July": 7, "August": 8, "September": 9, "October": 10, "November": 11, "December": 12,
}
_EN_DATE = re.compile(r"\b(" + "|".join(_MONTHS) + r")\s+(\d{1,2}),\s*(\d{4})\b")


def _localize_dates(text: str) -> str:
    text = _EN_DATE.sub(
        lambda m: f"{m.group(3)}年{_MONTHS[m.group(1)]}月{int(m.group(2))}日",
        text,
    )
    text = re.sub(r"\|\s*Recheck:\s*", "｜复查：", text)
    return re.sub(r"\|\s*Full Audit\s*$", "｜完整审计", text)


def translate_core(core: str) -> str | None:
    """Return the Chinese localisation for one stripped text value, or None."""
    if not core:
        return None
    if core in EXACT:
        return EXACT[core]
    heading = _NUM_HEADING.match(core)
    if heading:
        number, dot, rest = heading.groups()
        if dot or "." in number:
            translated = EXACT.get(rest)
            if translated is not None:
                return f"{number}{dot} {translated}"
    for pattern, replacement in _PATTERNS:
        if pattern.match(core):
            return _localize_dates(pattern.sub(replacement, core))
    if core.endswith(" SEO Audit Report"):
        return core[: -len(" SEO Audit Report")] + " SEO 审计报告"
    if core.endswith(" Google SEO Report"):
        return core[: -len(" Google SEO Report")] + " Google SEO 报告"
    return None


def translate_text(text: str) -> str:
    """Translate one text/attribute value while preserving surrounding whitespace."""
    if not text:
        return text
    lead = text[: len(text) - len(text.lstrip())]
    trail = text[len(text.rstrip()) :]
    core = _html.unescape(text.strip())
    translated = translate_core(core)
    if translated is None:
        return text
    return lead + _html.escape(translated, quote=False) + trail


def _localize_css(block: str) -> str:
    block = block.replace('content: "Confidential"', 'content: "机密"')
    block = block.replace(
        'content: "Page " counter(page) " of " counter(pages)',
        'content: "第 " counter(page) " 页 / 共 " counter(pages) " 页"',
    )
    block = block.replace("SEO Audit Report", "SEO 审计报告").replace("Google SEO Report", "Google SEO 报告")
    return block


_ATTR_RE = re.compile(r'(\b(?:aria-label|placeholder|title|alt)=")([^"]*)(")')
_TAG_SPLIT_RE = re.compile(r"(<[^>]+>)")
_SCRIPT_STYLE_RE = re.compile(r"(<script\b[^>]*>[\s\S]*?</script>|<style\b[^>]*>[\s\S]*?</style>)", re.I)


def localize_html(document: str) -> str:
    """Localise the fixed UI strings in a generated report HTML document."""
    if not isinstance(document, str) or not document:
        return document
    document = document.replace('<html lang="en">', '<html lang="zh-CN">', 1)
    parts = _SCRIPT_STYLE_RE.split(document)
    out: list[str] = []
    for index, part in enumerate(parts):
        if index % 2 == 1:
            # Script stays verbatim; style only has footer/content strings localised.
            out.append(_localize_css(part) if part.lstrip().lower().startswith("<style") else part)
            continue
        for piece in _TAG_SPLIT_RE.split(part):
            if piece.startswith("<") and piece.endswith(">"):
                out.append(_ATTR_RE.sub(
                    lambda m: m.group(1) + translate_text(_html.unescape(m.group(2))) + m.group(3),
                    piece,
                ))
            else:
                out.append(translate_text(piece))
    return "".join(out)


def localize_xlsx(path: str) -> bool:
    """Localise sheet names and fixed label cells in a generated XLSX workbook."""
    try:
        import openpyxl
    except ImportError:
        return False
    workbook = openpyxl.load_workbook(path)
    for sheet in workbook.worksheets:
        sheet.title = SHEET_NAMES.get(sheet.title, sheet.title)[:31]
        for row in sheet.iter_rows():
            for cell in row:
                value: Any = cell.value
                if not isinstance(value, str):
                    continue
                stripped = value.strip()
                translated = translate_core(stripped)
                if translated is not None and translated != stripped:
                    cell.value = translated
    workbook.save(path)
    return True
