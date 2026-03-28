"""
报告导出模块
支持 JSON/HTML/Markdown 格式的报告导出
"""

from .base_exporter import BaseExporter
from .json_exporter import JSONExporter
from .html_exporter import HTMLExporter
from .markdown_exporter import MarkdownExporter


def export_report(report, format: str, path: str) -> str:
    """
    统一报告导出入口

    Args:
        report: AnalysisReport 对象
        format: 导出格式 ('json', 'html', 'markdown')
        path: 输出文件路径

    Returns:
        导出后的文件路径

    Raises:
        ValueError: 当格式不支持时
    """
    format = format.lower().strip()

    if format == 'json':
        exporter = JSONExporter()
    elif format == 'html':
        exporter = HTMLExporter()
    elif format == 'markdown':
        exporter = MarkdownExporter()
    else:
        raise ValueError(f"不支持的导出格式: {format}。支持的格式: json, html, markdown")

    return exporter.export(report, path)


__all__ = [
    'BaseExporter',
    'JSONExporter',
    'HTMLExporter',
    'MarkdownExporter',
    'export_report',
]