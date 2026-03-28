"""
HTML 导出器
将分析报告导出为带样式的 HTML 格式
"""

from pathlib import Path
from typing import TYPE_CHECKING

from .base_exporter import BaseExporter

if TYPE_CHECKING:
    from ..models import AnalysisReport


class HTMLExporter(BaseExporter):
    """
    HTML 格式报告导出器

    将 AnalysisReport 导出为带样式的 HTML 文件
    """

    def export(self, report: 'AnalysisReport', path: str) -> str:
        """
        导出报告为 HTML 格式

        Args:
            report: AnalysisReport 对象
            path: 输出文件路径

        Returns:
            导出后的文件路径
        """
        html_content = self._build_html_template(report)

        # 确保输出目录存在
        output_path = Path(path)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        # 写入 HTML 文件
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(html_content)

        return str(output_path)

    def _build_html_template(self, report: 'AnalysisReport') -> str:
        """
        构建 HTML 模板

        Args:
            report: AnalysisReport 对象

        Returns:
            HTML 字符串
        """
        record = report.record
        timeline = report.timeline
        reverse_narrative = report.reverse_narrative
        diff_result = report.diff_result

        # 生成时间线 HTML
        timeline_html = self._build_timeline_html(timeline)

        # 生成逆向叙事 HTML
        reverse_narrative_html = self._build_reverse_narrative_html(reverse_narrative)

        # 生成差异结果 HTML
        diff_html = self._build_diff_html(diff_result)

        # 生成建议 HTML
        suggestions_html = self._build_suggestions_html(report.suggestions)

        html = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>病历逆向叙事分析报告 - {report.report_id}</title>
    <style>
        * {{
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }}
        body {{
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
            line-height: 1.6;
            color: #333;
            background-color: #f5f5f5;
            padding: 20px;
        }}
        .container {{
            max-width: 1200px;
            margin: 0 auto;
            background: white;
            border-radius: 8px;
            box-shadow: 0 2px 10px rgba(0,0,0,0.1);
            padding: 40px;
        }}
        .header {{
            border-bottom: 3px solid #007bff;
            padding-bottom: 20px;
            margin-bottom: 30px;
        }}
        .header h1 {{
            color: #007bff;
            font-size: 28px;
            margin-bottom: 10px;
        }}
        .report-meta {{
            display: flex;
            gap: 20px;
            color: #666;
            font-size: 14px;
        }}
        .report-meta span {{
            display: flex;
            align-items: center;
        }}
        .section {{
            margin-bottom: 30px;
        }}
        .section-title {{
            font-size: 18px;
            color: #333;
            border-left: 4px solid #007bff;
            padding-left: 12px;
            margin-bottom: 15px;
        }}
        .card {{
            background: #f8f9fa;
            border-radius: 6px;
            padding: 20px;
            margin-bottom: 15px;
        }}
        .card-title {{
            font-weight: bold;
            color: #495057;
            margin-bottom: 10px;
        }}
        .info-grid {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(250px, 1fr));
            gap: 15px;
        }}
        .info-item {{
            display: flex;
            flex-direction: column;
        }}
        .info-label {{
            font-size: 12px;
            color: #666;
            text-transform: uppercase;
        }}
        .info-value {{
            font-size: 14px;
            color: #333;
        }}
        .confidence-badge {{
            display: inline-block;
            padding: 4px 10px;
            border-radius: 12px;
            font-size: 12px;
            font-weight: bold;
        }}
        .confidence-high {{
            background: #f8d7da;
            color: #721c24;
        }}
        .confidence-medium {{
            background: #fff3cd;
            color: #856404;
        }}
        .confidence-low {{
            background: #d4edda;
            color: #155724;
        }}
        .timeline {{
            position: relative;
            padding-left: 30px;
        }}
        .timeline::before {{
            content: '';
            position: absolute;
            left: 10px;
            top: 0;
            bottom: 0;
            width: 2px;
            background: #dee2e6;
        }}
        .timeline-item {{
            position: relative;
            margin-bottom: 20px;
        }}
        .timeline-item::before {{
            content: '';
            position: absolute;
            left: -24px;
            top: 5px;
            width: 10px;
            height: 10px;
            border-radius: 50%;
            background: #007bff;
        }}
        .timeline-time {{
            font-size: 12px;
            color: #666;
        }}
        .timeline-content {{
            font-size: 14px;
            color: #333;
        }}
        .timeline-type {{
            display: inline-block;
            font-size: 11px;
            padding: 2px 8px;
            border-radius: 4px;
            background: #e9ecef;
            color: #495057;
            margin-left: 10px;
        }}
        .omission-item {{
            background: #fff3cd;
            border-left: 4px solid #ffc107;
            padding: 15px;
            margin-bottom: 15px;
            border-radius: 4px;
        }}
        .omission-item.high {{
            background: #f8d7da;
            border-left-color: #dc3545;
        }}
        .omission-header {{
            display: flex;
            justify-content: space-between;
            align-items: center;
            margin-bottom: 8px;
        }}
        .omission-category {{
            font-weight: bold;
            color: #333;
        }}
        .omission-desc {{
            color: #495057;
            font-size: 14px;
        }}
        .suggestion-item {{
            padding: 10px 15px;
            background: #d4edda;
            border-left: 4px solid #28a745;
            margin-bottom: 10px;
            border-radius: 4px;
            font-size: 14px;
        }}
        .text-content {{
            background: #f8f9fa;
            padding: 15px;
            border-radius: 4px;
            white-space: pre-wrap;
            font-family: "Consolas", "Monaco", monospace;
            font-size: 13px;
            max-height: 300px;
            overflow-y: auto;
        }}
        .footer {{
            margin-top: 40px;
            padding-top: 20px;
            border-top: 1px solid #dee2e6;
            text-align: center;
            color: #666;
            font-size: 12px;
        }}
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>病历逆向叙事分析报告</h1>
            <div class="report-meta">
                <span>报告ID: {report.report_id}</span>
                <span>生成时间: {self._format_datetime(report.created_at)}</span>
                <span>处理耗时: {report.processing_time:.2f}秒</span>
            </div>
        </div>

        <!-- 基本信息 -->
        <div class="section">
            <h2 class="section-title">患者信息</h2>
            <div class="card">
                <div class="info-grid">
                    <div class="info-item">
                        <span class="info-label">患者ID</span>
                        <span class="info-value">{record.patient_id}</span>
                    </div>
                    <div class="info-item">
                        <span class="info-label">科室</span>
                        <span class="info-value">{record.department or '未填写'}</span>
                    </div>
                    <div class="info-item">
                        <span class="info-label">入院时间</span>
                        <span class="info-value">{self._format_datetime(record.admission_time)}</span>
                    </div>
                    <div class="info-item">
                        <span class="info-label">出院时间</span>
                        <span class="info-value">{self._format_datetime(record.discharge_time)}</span>
                    </div>
                    <div class="info-item">
                        <span class="info-label">主要诊断</span>
                        <span class="info-value">{record.diagnosis or '未填写'}</span>
                    </div>
                    <div class="info-item">
                        <span class="info-label">出院结局</span>
                        <span class="info-value">{record.discharge_outcome or '未填写'}</span>
                    </div>
                </div>
            </div>
        </div>

        <!-- 时间线 -->
        <div class="section">
            <h2 class="section-title">临床事件时间线</h2>
            <div class="card">
                {timeline_html}
            </div>
        </div>

        <!-- 逆向叙事 -->
        <div class="section">
            <h2 class="section-title">逆向叙事分析</h2>
            <div class="card">
                <div class="card-title">
                    置信度:
                    <span class="confidence-badge {self._get_confidence_class(reverse_narrative.confidence)}">
                        {self._format_confidence(reverse_narrative.confidence)}
                    </span>
                </div>
                {reverse_narrative_html}
            </div>
        </div>

        <!-- 差异结果 -->
        <div class="section">
            <h2 class="section-title">遗漏线索分析</h2>
            <div class="card">
                {diff_html}
            </div>
        </div>

        <!-- 建议 -->
        <div class="section">
            <h2 class="section-title">综合建议</h2>
            {suggestions_html}
        </div>

        <div class="footer">
            由病历逆向叙事生成器自动生成 | {self._format_datetime(report.created_at)}
        </div>
    </div>
</body>
</html>"""
        return html

    def _build_timeline_html(self, timeline) -> str:
        """构建时间线 HTML"""
        if not timeline or not timeline.events:
            return '<p>暂无时间线数据</p>'

        sorted_events = sorted(timeline.events, key=lambda e: e.timestamp)
        items_html = []

        for event in sorted_events:
            items_html.append(f"""
                <div class="timeline-item">
                    <div class="timeline-time">{self._format_datetime(event.timestamp)}</div>
                    <div class="timeline-content">
                        {event.description}
                        <span class="timeline-type">{event.event_type.value}</span>
                    </div>
                </div>
            """)

        return f'<div class="timeline">{"".join(items_html)}</div>'

    def _build_reverse_narrative_html(self, reverse_narrative) -> str:
        """构建逆向叙事 HTML"""
        html_parts = []

        if reverse_narrative.generated_text:
            html_parts.append(f'<div class="text-content">{reverse_narrative.generated_text}</div>')

        if reverse_narrative.basis:
            html_parts.append('<h4 style="margin: 15px 0 10px;">推导依据:</h4>')
            html_parts.append('<ul>')
            for basis in reverse_narrative.basis:
                html_parts.append(f'<li>{basis}</li>')
            html_parts.append('</ul>')

        if reverse_narrative.evidence_items:
            html_parts.append('<h4 style="margin: 15px 0 10px;">支撑证据:</h4>')
            html_parts.append('<ul>')
            for evidence in reverse_narrative.evidence_items:
                html_parts.append(f'<li>{evidence}</li>')
            html_parts.append('</ul>')

        return ''.join(html_parts) if html_parts else '<p>暂无逆向叙事数据</p>'

    def _build_diff_html(self, diff_result) -> str:
        """构建差异结果 HTML"""
        if not diff_result.omissions:
            return '<p>未发现明显遗漏线索</p>'

        html_parts = []
        for omission in diff_result.omissions:
            conf_class = 'high' if omission.confidence >= 0.7 else ''
            conf_level = '高' if omission.confidence >= 0.7 else ('中' if omission.confidence >= 0.5 else '低')

            html_parts.append(f"""
                <div class="omission-item {conf_class}">
                    <div class="omission-header">
                        <span class="omission-category">[{omission.category}] {omission.location or '未知位置'}</span>
                        <span class="confidence-badge confidence-{'high' if omission.confidence >= 0.7 else 'medium' if omission.confidence >= 0.5 else 'low'}">
                            {conf_level}置信度 ({self._format_confidence(omission.confidence)})
                        </span>
                    </div>
                    <div class="omission-desc">{omission.description}</div>
                </div>
            """)

        return ''.join(html_parts)

    def _build_suggestions_html(self, suggestions: list) -> str:
        """构建建议 HTML"""
        if not suggestions:
            return '<p>暂无建议</p>'

        html_parts = []
        for suggestion in suggestions:
            html_parts.append(f'<div class="suggestion-item">{suggestion}</div>')

        return ''.join(html_parts)

    def _get_confidence_class(self, confidence: float) -> str:
        """获取置信度样式类"""
        if confidence >= 0.8:
            return 'confidence-high'
        elif confidence >= 0.5:
            return 'confidence-medium'
        else:
            return 'confidence-low'