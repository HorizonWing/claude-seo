"""Tests for the DSH Chinese report localisation helper."""
from __future__ import annotations

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HELPER = ROOT / "dsh" / "zh_report.py"


def _load_helper():
    spec = importlib.util.spec_from_file_location("claude_seo_zh_report_test", HELPER)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_localize_html_translates_ui_labels_and_keeps_script_and_code():
    helper = _load_helper()
    doc = (
        '<!DOCTYPE html><html lang="en"><head><title>example.com - SEO Audit Report</title>'
        '<style>.Executive Summary { color: red; }</style></head><body>'
        '<h2>1. Executive Summary</h2><h3>2.1 Technical SEO</h3>'
        '<button>Copy Remaining as Markdown</button><button>Print / Save PDF</button>'
        '<span>Audited December 18, 2026</span><span>0 of 12 fixes checked</span>'
        '<th>Keyword</th><th>Difficulty</th><th>Critical</th>'
        '<input placeholder="Search findings...">'
        '<code>const severity = "Critical"</code>'
        '<script>const label = "Copy Remaining as Markdown";</script></body></html>'
    )
    out = helper.localize_html(doc)
    assert 'lang="zh-CN"' in out
    assert "<title>example.com - SEO 审计报告</title>" in out
    assert "1. 执行摘要" in out
    assert "2.1 技术 SEO" in out
    assert "复制剩余项为 Markdown" in out
    assert "打印 / 保存 PDF" in out
    assert "审计日期：2026年12月18日" in out
    assert "已检查 0/12 项修复" in out
    assert "<th>关键词</th>" in out and "<th>难度</th>" in out and "<th>严重</th>" in out
    assert 'placeholder="搜索问题…"' in out
    assert 'const severity = "Critical"' in out
    assert 'const label = "Copy Remaining as Markdown";' in out
    assert ".Executive Summary { color: red; }" in out


def test_translate_core_exact_and_patterns():
    helper = _load_helper()
    assert helper.translate_core("1. Executive Summary") == "1. 执行摘要"
    assert helper.translate_core("SEO Health Score") == "SEO 健康总分"
    assert helper.translate_core("All Categories") == "全部分类"
    assert helper.translate_core("example.com - SEO Audit Report") == "example.com - SEO 审计报告"
    assert helper.translate_core("12 Pages Crawled") == "已抓取 12 页"
    assert helper.translate_core("Some dynamic English title") is None


def test_localize_xlsx_labels_when_openpyxl_is_available(tmp_path: Path):
    pytest = __import__("pytest")
    openpyxl = pytest.importorskip("openpyxl")
    helper = _load_helper()
    book = openpyxl.Workbook()
    sheet = book.active
    sheet.title = "Summary"
    sheet.append(["SEO Audit Report", ""])
    sheet.append(["Domain", "example.com"])
    sheet.append(["SEO Health Score", 82])
    other = book.create_sheet("Findings")
    other.append(["Category", "Severity", "Title", "Description"])
    other.append(["Technical SEO", "High", "Some dynamic title", "Some dynamic description"])
    path = tmp_path / "report.xlsx"
    book.save(path)
    assert helper.localize_xlsx(str(path)) is True
    reloaded = openpyxl.load_workbook(path)
    assert reloaded.sheetnames == ["摘要", "问题清单"]
    summary = reloaded["摘要"]
    assert summary["A1"].value == "SEO 审计报告"
    assert summary["A2"].value == "域名"
    assert summary["B2"].value == "example.com"
    assert summary["A3"].value == "SEO 健康总分"
    assert summary["B3"].value == 82
    findings = reloaded["问题清单"]
    assert [findings.cell(1, c).value for c in range(1, 5)] == ["分类", "严重程度", "标题", "描述"]
    assert findings["C2"].value == "Some dynamic title"
