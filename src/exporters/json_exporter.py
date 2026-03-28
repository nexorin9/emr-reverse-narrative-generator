"""
JSON 导出器
将分析报告导出为 JSON 格式
"""

import json
from pathlib import Path
from typing import TYPE_CHECKING

from .base_exporter import BaseExporter

if TYPE_CHECKING:
    from ..models import AnalysisReport


class JSONExporter(BaseExporter):
    """
    JSON 格式报告导出器

    将 AnalysisReport 导出为格式化的 JSON 文件
    """

    def export(self, report: 'AnalysisReport', path: str) -> str:
        """
        导出报告为 JSON 格式

        Args:
            report: AnalysisReport 对象
            path: 输出文件路径

        Returns:
            导出后的文件路径
        """
        # 将报告转换为字典
        report_dict = report.to_dict()

        # 确保输出目录存在
        output_path = Path(path)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        # 写入 JSON 文件（格式化）
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(report_dict, f, ensure_ascii=False, indent=2)

        return str(output_path)