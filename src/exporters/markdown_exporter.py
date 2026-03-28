"""
Markdown 导出器
将分析报告导出为 Markdown 格式
"""

from pathlib import Path
from typing import TYPE_CHECKING

from .base_exporter import BaseExporter

if TYPE_CHECKING:
    from ..models import AnalysisReport


class MarkdownExporter(BaseExporter):
    """
    Markdown 格式报告导出器

    将 AnalysisReport 导出为 Markdown 文件
    """

    def export(self, report: 'AnalysisReport', path: str) -> str:
        """
        导出报告为 Markdown 格式

        Args:
            report: AnalysisReport 对象
            path: 输出文件路径

        Returns:
            导出后的文件路径
        """
        md_content = self._build_markdown(report)

        # 确保输出目录存在
        output_path = Path(path)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        # 写入 Markdown 文件
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(md_content)

        return str(output_path)

    def _build_markdown(self, report: 'AnalysisReport') -> str:
        """
        构建 Markdown 内容

        Args:
            report: AnalysisReport 对象

        Returns:
            Markdown 字符串
        """
        record = report.record
        timeline = report.timeline
        reverse_narrative = report.reverse_narrative
        diff_result = report.diff_result

        md = f"""# 病历逆向叙事分析报告

## 基本信息

| 项目 | 内容 |
|------|------|
| 报告ID | {report.report_id} |
| 生成时间 | {self._format_datetime(report.created_at)} |
| 处理耗时 | {report.processing_time:.2f}秒 |

### 患者信息

- **患者ID**: {record.patient_id}
- **科室**: {record.department or '未填写'}
- **入院时间**: {self._format_datetime(record.admission_time)}
- **出院时间**: {self._format_datetime(record.discharge_time)}
- **主要诊断**: {record.diagnosis or '未填写'}
- **出院结局**: {record.discharge_outcome or '未填写'}

"""

        # 时间线部分
        md += "## 临床事件时间线\n\n"
        if timeline and timeline.events:
            sorted_events = sorted(timeline.events, key=lambda e: e.timestamp)
            for event in sorted_events:
                md += f"- **{self._format_datetime(event.timestamp)}** [{event.event_type.value}] {event.description}\n"
        else:
            md += "暂无时间线数据\n"
        md += "\n"

        # 逆向叙事部分
        md += "## 逆向叙事分析\n\n"
        md += f"**置信度**: {self._format_confidence(reverse_narrative.confidence)}\n\n"

        if reverse_narrative.generated_text:
            md += "### 生成文本\n\n"
            md += f"```\n{reverse_narrative.generated_text}\n```\n\n"

        if reverse_narrative.basis:
            md += "### 推导依据\n\n"
            for basis in reverse_narrative.basis:
                md += f"- {basis}\n"
            md += "\n"

        if reverse_narrative.evidence_items:
            md += "### 支撑证据\n\n"
            for evidence in reverse_narrative.evidence_items:
                md += f"- {evidence}\n"
            md += "\n"

        # 差异结果部分
        md += "## 遗漏线索分析\n\n"
        if diff_result.omissions:
            for omission in diff_result.omissions:
                conf_level = '高' if omission.confidence >= 0.7 else ('中' if omission.confidence >= 0.5 else '低')
                conf_emoji = '🔴' if omission.confidence >= 0.7 else ('🟡' if omission.confidence >= 0.5 else '🟢')
                md += f"### {conf_emoji} [{omission.category}] {omission.location or '未知位置'}\n\n"
                md += f"- **置信度**: {conf_level} ({self._format_confidence(omission.confidence)})\n"
                md += f"- **描述**: {omission.description}\n\n"
        else:
            md += "未发现明显遗漏线索\n\n"

        # 建议部分
        md += "## 综合建议\n\n"
        if report.suggestions:
            for i, suggestion in enumerate(report.suggestions, 1):
                md += f"{i}. {suggestion}\n"
        else:
            md += "暂无建议\n"

        # 页脚
        md += f"""
---

*由病历逆向叙事生成器自动生成 | {self._format_datetime(report.created_at)}*
"""

        return md