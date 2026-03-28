"""
导出器基类
定义报告导出的通用接口
"""

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ..models import AnalysisReport


class BaseExporter(ABC):
    """
    报告导出器基类

    所有导出器必须实现 export 方法
    """

    @abstractmethod
    def export(self, report: 'AnalysisReport', path: str) -> str:
        """
        导出报告到指定路径

        Args:
            report: AnalysisReport 对象
            path: 输出文件路径

        Returns:
            导出后的文件路径
        """
        pass

    def _format_confidence(self, confidence: float) -> str:
        """格式化置信度为百分比字符串"""
        return f"{confidence * 100:.1f}%"

    def _format_datetime(self, dt) -> str:
        """格式化日期时间"""
        if hasattr(dt, 'strftime'):
            return dt.strftime('%Y-%m-%d %H:%M:%S')
        return str(dt)

    def _get_confidence_color(self, confidence: float) -> str:
        """根据置信度返回颜色代码（用于HTML）"""
        if confidence >= 0.8:
            return '#dc3545'  # 红色 - 高
        elif confidence >= 0.5:
            return '#ffc107'  # 黄色 - 中
        else:
            return '#28a745'  # 绿色 - 低