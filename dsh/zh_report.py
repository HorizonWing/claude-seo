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
from typing import Any, Callable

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
    "Interactive controls are inactive because scripts are blocked in this preview. Open the file in a browser tab to use the filters.": "交互控件未生效：当前预览环境阻止了脚本。请在浏览器标签页中打开此文件以使用筛选。",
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
    # --- Remaining fixed template strings (pure-Chinese report) ---
    "Recommendations": "建议",
    "Recommendation:": "建议：",
    "Source: on-page FAQ headings of indexable pages (onsite)": "来源：可索引页面的站内 FAQ 标题（站内）",
    "Source: Question-mining fallback": "来源：问题挖掘兜底",
    "Prioritized Action Items": "优先行动项",
    "Implementation Roadmap": "实施路线图",
    "Score:": "得分：",
    "Weighted Overall": "加权总评",
    "Summary": "摘要",
    "Score (0-100)": "得分（0-100）",
    "Result": "结果",
    "Total Findings": "问题总数",
    "Total Impressions": "总展示次数",
    "Average CTR": "平均点击率",
    "Queries Found": "查询数",
    "appeared in": "出现在",
    "unique search queries with": "个不同搜索查询中，共",
    "total impressions during this period.": "次展示（本周期内）。",
    "Critical:": "严重：",
    "High:": "高：",
    "Medium:": "中：",
    "Low:": "低：",
    "Info:": "提示：",
    "Total:": "总计：",
    "Informational:": "信息型：",
    "Commercial:": "商业型：",
    "Transactional:": "交易型：",
    "Other:": "其他：",
    "Quick Wins": "速赢项",
    "Strategic Bets": "战略性投入",
    "Fill-Ins": "补充项",
    "Low Priority": "低优先级",
    "High Impact / Low Effort": "高影响 / 低投入",
    "High Impact / High Effort": "高影响 / 高投入",
    "Low Impact / Low Effort": "低影响 / 低投入",
    "Low Impact / High Effort": "低影响 / 高投入",
    "Implementation Effort": "实施投入",
    "Expected Impact": "预期影响",
    "Low Effort": "低投入",
    "High Effort": "高投入",
    "Opportunity Priority": "机会优先级",
    "Search Intent Mix": "搜索意图构成",
    "Answered (Yes):": "已回答（是）：",
    "Partial:": "部分回答：",
    "Unanswered Gap (No):": "未覆盖缺口（否）：",
    "Visibility vs. Domain Citation Gap": "可见性与域名引用差距",
    "Brand / Topic Appeared in Results": "品牌 / 主题出现在结果中",
    "Own Domain Directly Cited": "直接引用本站域名",
    "On-Site Question Coverage": "站内问题覆盖",
    "Keyword Opportunity & Intent Mix": "关键词机会与意图构成",
    "Findings Severity Distribution": "问题严重程度分布",
    "Category Score Radar Chart": "分类得分雷达图",
    "30-Day Recheck Target:": "30 天复查目标：",
    "Target Recheck Date:": "目标复查日期：",
    "Review Required:": "需复核：",
    "TO CONFIRM:": "待确认：",
    "Unconfirmed facts to verify before deploying fix-kit files:": "部署修复包文件前需核实的未确认事实：",
    "Implementation-ready snippets for engineers and CMS editors. Review all placeholders and verify against production configuration before deploying.": "面向工程师与 CMS 编辑的即用代码片段。部署前请复核所有占位符并与生产配置核对。",
    "Competitors Compared:": "对比竞品：",
    "Canonical Name:": "规范名称：",
    "Alternate Names:": "别名：",
    "Verified Profiles & Directories": "已验证档案与目录站",
    "Cross-Page & Off-Site Fact Contradictions": "跨页与站外事实矛盾",
    "Bing Links Returned": "Bing 返回链接数",
    "Referring Domains": "引用域名",
    "Anchor Distribution": "锚文本分布",
    "Follow Ratio": "Dofollow 比例",
    "Toxic Ratio": "有毒链接比例",
    "Link Velocity": "链接增长速度",
    "Homepage Anchors": "首页锚文本数",
    "Homepage External Outbound": "首页外部出站链接",
    "Competitor Gap": "竞品差距",
    "Not assessed": "未评估",
    "AI Readiness Score": "AI 就绪度得分",
    "Agentic Browsing": "智能体浏览",
    "allowed": "允许",
    "allowed (robots may not apply)": "允许（robots 可能不适用）",
    "Desktop": "桌面端",
    "Mobile": "移动端",
    "Verified above-the-fold page captures rendered during the audit for desktop and mobile visual inspection.": "审计过程中渲染并核验的桌面端与移动端首屏截图，用于视觉检查。",
    "Prioritized action items based on the data collected. Items are ranked by expected impact on search visibility and user experience.": "基于已收集数据整理的优先行动项，按对搜索可见度与用户体验的预期影响排序。",
    "No critical issues detected.": "未发现严重问题。",
    "Continue monitoring Core Web Vitals and search performance regularly.": "持续定期监控核心网页指标与搜索表现。",
    "Week 1: Quick Wins": "第 1 周：速赢项",
    "Verify all monitoring dashboards are active": "确认所有监控看板均已启用",
    "Weeks 2 to 3: Performance & Indexation": "第 2–3 周：性能与索引",
    "Maintain current performance levels and monitor trends": "保持当前性能水平并监控趋势",
    "Week 4: Content & Search Optimization": "第 4 周：内容与搜索优化",
    "Review and improve content depth for underperforming pages": "复核并加深表现不佳页面的内容深度",
    "Set up ongoing monitoring and reporting cadence": "建立持续的监控与报告节奏",
    "ATF screenshots (audit-local script)": "首屏截图（审计本地脚本）",
    "GSC (no site-specific property configured)": "GSC（未配置站点专属媒体资源）",
    "GA4 (no site mapping)": "GA4（无站点映射）",
    "GA4 (Permission denied)": "GA4（无权限）",
    "CrUX API (403)": "CrUX API（403）",
    "DataForSEO (paid, not used)": "DataForSEO（付费，未使用）",
    "drift baseline": "漂移基线",
    "Unavailable Data Sources:": "不可用的数据来源：",
    "Data Limitations & Caveats": "数据限制与说明",
    "| Pages Crawled:": "｜已抓取页数：",
    "| HTML Pages:": "｜HTML 页面：",
    "| Sitemap URLs:": "｜Sitemap URL 数：",
    "URL Inspection API: 2,000 inspections/day per property.": "URL Inspection API：每个媒体资源每日 2,000 次检查。",
    "Search Analytics data has a 2-3 day lag. Data available for ~16 months.": "Search Analytics 数据有 2–3 天延迟，可回溯约 16 个月。",
    "web_search proxy; not a live assistant answer; no numeric platform scores": "web_search 代理结果；非实时助手回答；无平台数值评分",
    "Key Findings & Priority Issues:": "关键发现与优先问题：",
    "Quick Wins:": "速赢项：",
    "Data Source:": "数据来源：",
    "Period:": "周期：",
    "Property:": "媒体资源：",
    "Type:": "类型：",
    "Impact:": "影响：",
    "Effort:": "投入：",
    "Not ranking": "未排名",
    "unmeasured": "未测量",
    "None observed": "未观察到",
    "Yes": "是",
    "No": "否",
    "None": "无",
    "Used": "已使用",
    "Competitors": "竞品",
    "listed": "已收录",
    "No matching findings for the active filter.": "没有符合当前筛选条件的问题。",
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

_FIX_TYPE: dict[str, str] = {
    "paste": "可直接粘贴", "guide": "指南", "snippet": "代码片段", "csv": "CSV", "jsonld": "JSON-LD",
    "json": "JSON", "txt": "文本", "md": "Markdown", "config": "配置", "code": "代码",
}


def _enum(value: str) -> str:
    value = value.strip()
    return _translate_tokens(value) or value or "—"


def _localize_fix_kit_target(m: "re.Match[str]") -> str:
    """Target: <path> | Type: <kind> | Impact: <sev> | Effort: <size>."""
    kind = m.group(2).strip()
    kind = _FIX_TYPE.get(kind.lower(), kind)
    return f"目标：{m.group(1).strip()} ｜类型：{kind} ｜影响：{_enum(m.group(3))} ｜投入：{_enum(m.group(4))}"


_NUM_HEADING = re.compile(r"^(\d+(?:\.\d+)*)(\.?)\s+(.+)$")

_PATTERNS: list[tuple[re.Pattern[str], "str | Callable"]] = [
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
    # Generated prose and composite labels
    (re.compile(r"^This report presents a comprehensive SEO audit of$"), "本报告是对以下站点的全面 SEO 审计："),
    (re.compile(r"^for a$"), "，站点类型："),
    (re.compile(r"^,? generated on (.+?)\. Findings combine technical, content, schema, performance, visual, and search-readiness evidence as available\.$"),
     r"，生成于 \1。发现项整合了可获取的技术、内容、结构化数据、性能、视觉与搜索就绪度证据。"),
    (re.compile(r"^site, generated on (.+?)\.$"), r"，生成于 \1。"),
    (re.compile(r"^Report generated by Claude SEO for (.+?), ([A-Z][a-z]+ \d{1,2}, \d{4})\.$"), r"报告由 Claude SEO 生成，目标 \1，\2。"),
    (re.compile(r"^Period:\s*(.+?)\s+to\s+(.+?)\s+\|\s*Property:\s*(.+)$"), r"周期：\1 至 \2 ｜媒体资源：\3"),
    (re.compile(r"^Point-in-Time Snapshot Disclaimer \(Captured: ([^,]+), Method: (.+)\):$"), r"时点快照说明（采集：\1，方法：\2）："),
    (re.compile(r"^Effort:\s*(.*)$"), lambda m: "投入：" + (_translate_tokens(m.group(1).strip()) or m.group(1).strip() or "—")),
    (re.compile(r"^(.*) \((Critical|High|Medium|Low|Info)\)$"), lambda m: f"{EXACT.get(m.group(1), m.group(1))}（{EXACT.get(m.group(2), m.group(2))}）"),
    (re.compile(r"^(\d+) Target Keywords?$"), r"\1 个目标关键词"),
    (re.compile(r"^(\d+) Tested Queries$"), r"\1 个测试查询"),
    (re.compile(r"^(\d+)% Fully Answered \((\d+)/(\d+)\)$"), r"\1% 已完整回答（\2/\3）"),
    (re.compile(r"^(.+) across (\d+) target keywords\.$"), lambda m: f"{EXACT.get(m.group(1), m.group(1))}，覆盖 {m.group(2)} 个目标关键词。"),
    (re.compile(r"^(.+) across (\d+) People Also Ask & buyer questions\.$"), lambda m: f"{EXACT.get(m.group(1), m.group(1))}，覆盖 {m.group(2)} 个 PAA 与购买类问题。"),
    (re.compile(r"^(Category Score Breakdown) \(inline vector chart; dashed line marks the (\d+)/100 target\)\.$"), lambda m: f"{EXACT[m.group(1)]}（内联矢量图；虚线为 {m.group(2)}/100 目标线）。"),
    (re.compile(r"^(.+) across all audited categories\.$"), lambda m: f"{EXACT.get(m.group(1), m.group(1))}（覆盖全部审计分类）。"),
    (re.compile(r"^(.+) \(comparing overall brand/topic presence against direct own-domain citations\)\.$"), lambda m: f"{EXACT.get(m.group(1), m.group(1))}（对比品牌/主题总体出现与直接引用本站域名）。"),
    (re.compile(r"^Target:\s*(.*?)\s*\|\s*Type:\s*(.*?)\s*\|\s*Impact:\s*(.*?)\s*\|\s*Effort:\s*(.*)$"), _localize_fix_kit_target),
    (re.compile(r"^Observed #(\d+) \((.+?)\)(.*)$"), r"观测 #\1（\2）\3"),
    (re.compile(r"^Not in top (\d+) \((.+?)\)$"), r"未进前 \1（\2）"),
    (re.compile(r"^Cc (.+)$"), r"CC \1"),
    (re.compile(r"^(\d+) of (\d+) URLs indexed$"), r"\1/\2 个 URL 已索引"),
    (re.compile(r"^\|\s*Full Audit\s*$"), "｜完整审计"),
    (re.compile(r"^Target \((\d+)\)$"), r"目标（\1）"),
    (re.compile(r"^Total: (\d+)$"), r"总计：\1"),
    (re.compile(r"^(.+) \((\d+)%\)$"), lambda m: f"{EXACT.get(m.group(1), m.group(1))}（{m.group(2)}%）"),
    (re.compile(r"^Source: (.+)$"), lambda m: "来源：" + (_translate_tokens(m.group(1)) or m.group(1))),
]

# Enum-like data values rendered verbatim from the audit JSON.
_PHRASES: dict[str, str] = {
    "no site link": "无站点链接", "name unverified": "名称未验证", "name missing": "名称缺失",
    "not assessed": "未评估", "name unverified; no site link": "名称未验证；无站点链接",
    "robots may not apply": "robots 可能不适用",
    "autocomplete_or_forum": "自动补全/论坛", "inferred_question": "推断问题", "onsite": "站内",
}
_TOKENS: dict[str, str] = {
    "critical": "严重", "high": "高", "medium": "中", "low": "低", "info": "提示",
    "unmeasured": "未测量", "observe": "观察", "brand": "品牌", "winning": "领先", "maintain": "保持",
    "new": "新增", "tofu": "认知期", "mofu": "考虑期", "bofu": "决策期",
    "commercial": "商业型", "transactional": "交易型", "informational": "信息型", "navigational": "导航型",
    "yes": "是", "no": "否", "none": "无", "allowed": "允许", "used": "已使用", "listed": "已收录",
    "stale": "过期", "missing": "缺失", "unverified": "未验证", "verified": "已验证",
    "name": "名称", "site": "站点", "link": "链接", "no site link": "无站点链接",
    "name unverified": "名称未验证", "name missing": "名称缺失", "not assessed": "未评估",
    "unknown": "未知", "pass": "通过", "fail": "未通过", "neutral": "中性",
}
_TOKEN_SPLIT = re.compile(r"([/;,_\-\s]+)")
_ENUM_like = re.compile(r"^[A-Za-z][A-Za-z /;,_\-]*$")
_TOKEN_CACHE: dict[str, str | None] = {}


def _translate_tokens(core: str) -> str | None:
    """Translate enum-like values such as 'Low-Medium' or 'stale; Name unverified; No site link'.

    Only strings whose every word is a known enum value or phrase are translated, so
    identifiers (crawl_site), keywords and other data stay untouched.
    """
    if core in _TOKEN_CACHE:
        return _TOKEN_CACHE[core]
    lowered = core.lower()
    if lowered in _PHRASES:
        return _PHRASES[lowered]
    if not _ENUM_like.match(core):
        return None
    groups = re.split(r"([;/\-_]+)", core)
    out: list[str] = []
    changed = False
    for group in groups:
        if not group:
            continue
        if re.fullmatch(r"[;/\-_]+", group):
            out.append({";": "；", "/": " / ", "_": "_", "-": "-"}[group[0]])
            continue
        key = group.strip().lower()
        if key in _PHRASES:
            out.append(_PHRASES[key])
            changed = True
            continue
        words = group.strip().split()
        for index, word in enumerate(words):
            wkey = word.lower()
            if wkey in _TOKENS:
                out.append(_TOKENS[wkey])
                changed = True
            else:
                return None
            if index < len(words) - 1:
                out.append(" ")
        out.append(" ")
    text = "".join(out).strip() if changed else None
    if text is not None:
        text = re.sub(r"\s*(；)\s*", r"\1", text)
        text = re.sub(r"\s*([_\-])\s*", r"\1", text)
        text = re.sub(r"(?<=[\u4e00-\u9fff])\s+(?=[\u4e00-\u9fff])", "", text)
    result = text
    _TOKEN_CACHE[core] = result
    return result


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
            if callable(replacement):
                return _localize_dates(replacement(pattern.match(core)))
            return _localize_dates(pattern.sub(replacement, core))
    tokens = _translate_tokens(core)
    if tokens is not None:
        return tokens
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
