"""
时间线构建器
将临床事件按时间顺序构建标准时间序列
"""

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Optional

from .models import (
    ClinicalEvent,
    Timeline,
    EventType,
)


@dataclass
class TimelineBuilder:
    """
    时间线构建器类

    将临床事件列表构建为标准化时间序列，支持排序、去重、合并相邻同类事件，
    并识别入院/在院/出院三个阶段。
    """
    events: list[ClinicalEvent] = field(default_factory=list)
    _sorted_events: list[ClinicalEvent] = field(default_factory=list, init=False)
    _phases: dict[str, tuple[datetime, datetime]] = field(default_factory=dict, init=False)

    def __post_init__(self):
        """初始化后自动构建时间线"""
        if self.events:
            self._sorted_events = self.build_timeline(self.events)

    def build_timeline(self, events: list[ClinicalEvent]) -> list[ClinicalEvent]:
        """
        构建时间线：按时间排序、去重、合并相邻同类事件

        Args:
            events: 原始临床事件列表

        Returns:
            标准化后的临床事件列表
        """
        if not events:
            return []

        # Step 1: 按时间排序
        sorted_events = sorted(events, key=lambda e: e.timestamp)

        # Step 2: 去重（相同时间、相同类型、相同描述的事件只保留一个）
        deduplicated = self._deduplicate(sorted_events)

        # Step 3: 合并相邻同类事件
        merged = self._merge_adjacent_events(deduplicated)

        # 更新内部状态
        self._sorted_events = merged

        return merged

    def _deduplicate(self, events: list[ClinicalEvent]) -> list[ClinicalEvent]:
        """去除重复事件"""
        if not events:
            return []

        deduplicated = []
        seen = set()

        for event in events:
            # 创建唯一键：时间戳+事件类型+描述前50字符
            key = (
                event.timestamp.isoformat(),
                event.event_type.value,
                event.description[:50] if event.description else ""
            )

            if key not in seen:
                seen.add(key)
                deduplicated.append(event)

        return deduplicated

    def _merge_adjacent_events(self, events: list[ClinicalEvent]) -> list[ClinicalEvent]:
        """合并相邻的同类事件"""
        if not events:
            return []

        if len(events) <= 1:
            return events

        merged = [events[0]]

        for i in range(1, len(events)):
            current = events[i]
            previous = merged[-1]

            # 检查是否可以合并：相同类型，描述相似，时间相近（5分钟内）
            time_diff = abs((current.timestamp - previous.timestamp).total_seconds())

            if (current.event_type == previous.event_type and
                self._is_similar_description(current.description, previous.description) and
                time_diff < 300):  # 5分钟内的相邻同类事件

                # 合并描述：保留更详细的描述
                if len(current.description) > len(previous.description):
                    merged[-1] = current
            else:
                merged.append(current)

        return merged

    def _is_similar_description(self, desc1: str, desc2: str) -> bool:
        """判断两个描述是否相似（简单实现：去除空白后比较前20字符）"""
        d1 = desc1.replace(" ", "").replace("\n", "")[:20] if desc1 else ""
        d2 = desc2.replace(" ", "").replace("\n", "")[:20] if desc2 else ""
        return d1 == d2

    def get_event_sequence(self) -> list[ClinicalEvent]:
        """
        返回标准化事件列表

        Returns:
            按时间排序的事件列表
        """
        return self._sorted_events

    def get_phase_boundaries(self) -> dict[str, tuple[datetime, datetime]]:
        """
        识别入院/在院/出院三个阶段

        Returns:
            阶段边界字典 {"入院": (start, end), "在院": (start, end), "出院": (start, end)}
        """
        if not self._sorted_events:
            return {}

        if len(self._sorted_events) < 2:
            # 只有一个事件时，无法划分阶段
            return {}

        sorted_events = self._sorted_events
        t0 = sorted_events[0].timestamp  # 入院时间
        t3 = sorted_events[-1].timestamp  # 出院时间

        total_duration = (t3 - t0).total_seconds()

        if total_duration <= 0:
            return {}

        # 入院阶段：住院总时长的前10%
        # 出院阶段：住院总时长的后10%
        # 在院阶段：中间80%
        admission_duration = total_duration * 0.1
        discharge_duration = total_duration * 0.1

        t1 = t0 + timedelta(seconds=admission_duration)
        t2 = t3 - timedelta(seconds=discharge_duration)

        self._phases = {
            "入院": (t0, t1),
            "在院": (t1, t2),
            "出院": (t2, t3),
        }

        return self._phases

    def get_events_by_phase(self) -> dict[str, list[ClinicalEvent]]:
        """
        按阶段分组获取事件

        Returns:
            阶段事件字典 {"入院": [events], "在院": [events], "出院": [events]}
        """
        if not self._phases:
            self.get_phase_boundaries()

        if not self._phases:
            return {"入院": [], "在院": self._sorted_events, "出院": []}

        phases = {"入院": [], "在院": [], "出院": []}

        for event in self._sorted_events:
            event_time = event.timestamp

            for phase_name, (start, end) in self._phases.items():
                if start <= event_time <= end:
                    phases[phase_name].append(event)
                    break

        return phases

    def get_event_types_distribution(self) -> dict[EventType, int]:
        """
        获取事件类型分布统计

        Returns:
            事件类型计数字典
        """
        distribution = {}
        for event in self._sorted_events:
            event_type = event.event_type
            distribution[event_type] = distribution.get(event_type, 0) + 1
        return distribution

    def get_duration_summary(self) -> dict[str, float]:
        """
        获取时间线时长汇总（小时）

        Returns:
            各阶段时长字典
        """
        if not self._phases:
            self.get_phase_boundaries()

        if not self._phases:
            return {}

        summary = {}
        for phase_name, (start, end) in self._phases.items():
            duration_hours = (end - start).total_seconds() / 3600
            summary[phase_name] = round(duration_hours, 2)

        return summary

    def to_timeline(self) -> Timeline:
        """
        转换为 Timeline 数据模型

        Returns:
            Timeline 对象
        """
        if not self._sorted_events:
            return Timeline(events=[])

        sorted_events = self.get_event_sequence()
        phases = self.get_phase_boundaries()

        timeline = Timeline(
            events=sorted_events,
            start_time=sorted_events[0].timestamp if sorted_events else None,
            end_time=sorted_events[-1].timestamp if sorted_events else None,
            phases=phases
        )

        return timeline


class TimelineVisualization:
    """
    时间线可视化类
    生成 ASCII 格式的时间线图
    """

    def __init__(self, timeline: Timeline):
        """
        初始化可视化器

        Args:
            timeline: Timeline 对象
        """
        self.timeline = timeline

    def render(self, max_width: int = 120) -> str:
        """
        渲染时间线为 ASCII 图

        Args:
            max_width: 最大宽度

        Returns:
            ASCII 时间线字符串
        """
        events = self.timeline.get_event_sequence()
        if not events:
            return "时间线为空"

        phases = self.timeline.get_phase_boundaries()
        if not phases:
            phases = {
                "入院": (events[0].timestamp, events[0].timestamp),
                "在院": (events[0].timestamp, events[-1].timestamp),
                "出院": (events[-1].timestamp, events[-1].timestamp),
            }

        # 计算时间范围
        t0 = events[0].timestamp
        t3 = events[-1].timestamp
        total_seconds = (t3 - t0).total_seconds()

        if total_seconds <= 0:
            total_seconds = 1

        # 生成头部
        header = self._render_header(t0, t3, max_width)

        # 生成阶段标记
        phase_bar = self._render_phase_bar(phases, t0, total_seconds, max_width)

        # 生成事件标记
        events_bar = self._render_events_bar(events, t0, total_seconds, max_width)

        # 生成事件描述
        event_descriptions = self._render_event_descriptions(events, phases, max_width)

        return "\n".join([
            header,
            "",
            phase_bar,
            events_bar,
            "",
            event_descriptions,
        ])

    def _render_header(self, start: datetime, end: datetime, max_width: int) -> str:
        """渲染时间线头部"""
        duration = end - start
        days = duration.days
        hours = duration.seconds // 3600

        title = f"时间线总览 (共 {days} 天 {hours} 小时)"
        return title.center(max_width)

    def _render_phase_bar(
        self,
        phases: dict[str, tuple[datetime, datetime]],
        t0: datetime,
        total_seconds: float,
        max_width: int
    ) -> str:
        """渲染阶段标记条"""
        if not phases:
            return ""

        bar_width = max_width - 20
        phase_markers = []

        for phase_name in ["入院", "在院", "出院"]:
            if phase_name in phases:
                start, end = phases[phase_name]
                start_ratio = (start - t0).total_seconds() / total_seconds
                end_ratio = (end - t0).total_seconds() / total_seconds

                start_pos = int(start_ratio * bar_width)
                end_pos = int(end_ratio * bar_width)

                phase_bar = [" "] * bar_width
                for i in range(start_pos, end_pos):
                    if 0 <= i < bar_width:
                        phase_bar[i] = "█"

                phase_markers.append(f"{phase_name}: {''.join(phase_bar)}")

        return "\n".join(phase_markers)

    def _render_events_bar(
        self,
        events: list[ClinicalEvent],
        t0: datetime,
        total_seconds: float,
        max_width: int
    ) -> str:
        """渲染事件标记条"""
        if not events:
            return ""

        bar_width = max_width - 20
        event_positions = []

        for event in events:
            ratio = (event.timestamp - t0).total_seconds() / total_seconds
            pos = int(ratio * bar_width)
            pos = min(max(pos, 0), bar_width - 1)
            event_positions.append(pos)

        # 构建事件标记行
        markers = [" "] * bar_width
        for pos in event_positions:
            markers[pos] = "│"

        return f"事件:     {''.join(markers)}"

    def _render_event_descriptions(
        self,
        events: list[ClinicalEvent],
        phases: dict[str, tuple[datetime, datetime]],
        max_width: int
    ) -> str:
        """渲染事件描述"""
        if not events:
            return ""

        lines = []
        current_phase = None
        phase_idx = {"入院": 0, "在院": 1, "出院": 2}
        current_idx = -1

        for i, event in enumerate(events):
            event_time = event.timestamp.strftime("%m-%d %H:%M")
            event_type = event.event_type.value
            desc = event.description[:30] + "..." if len(event.description) > 30 else event.description

            # 检测阶段变化
            new_phase = None
            if phases:
                for phase_name, (start, end) in phases.items():
                    if start <= event_time <= end:
                        new_phase = phase_name
                        break

            if new_phase and new_phase != current_phase:
                current_idx = phase_idx.get(new_phase, -1)
                current_phase = new_phase
                lines.append("")
                lines.append(f"─── {new_phase}阶段 ───")

            lines.append(f"  {i+1}. [{event_time}] {event_type}: {desc}")

        return "\n".join(lines)

    def render_compact(self) -> str:
        """
        渲染紧凑型时间线（单行）

        Returns:
            紧凑型时间线字符串
        """
        events = self.timeline.get_event_sequence()
        if not events:
            return "时间线为空"

        t0 = events[0].timestamp
        t3 = events[-1].timestamp

        markers = []
        for event in events:
            time_str = event.timestamp.strftime("%m-%d %H:%M")
            event_type = event.event_type.value[:2]
            markers.append(f"[{time_str}]{event_type}")

        return " → ".join(markers)


def build_timeline_from_events(events: list[ClinicalEvent]) -> Timeline:
    """
    便捷函数：从事件列表构建时间线

    Args:
        events: 临床事件列表

    Returns:
        Timeline 对象
    """
    builder = TimelineBuilder(events=events)
    return builder.to_timeline()
