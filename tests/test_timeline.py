"""
test_timeline.py - 时间线构建器单元测试
"""

import pytest
from datetime import datetime, timedelta

from src.timeline import TimelineBuilder, TimelineVisualization, build_timeline_from_events
from src.models import ClinicalEvent, Timeline, EventType, EventSource


class TestTimelineBuilder:
    """TimelineBuilder类测试"""

    def test_build_empty_timeline(self):
        """测试构建空时间线"""
        builder = TimelineBuilder(events=[])
        timeline = builder.to_timeline()

        assert timeline.events == []
        assert timeline.start_time is None
        assert timeline.end_time is None

    def test_build_timeline_sorting(self):
        """测试时间线按时间排序"""
        base_time = datetime(2024, 1, 15, 10, 0)

        events = [
            ClinicalEvent(
                event_type=EventType.DISCHARGE,
                timestamp=base_time + timedelta(hours=10),
                description="出院",
                source=EventSource.EMR,
            ),
            ClinicalEvent(
                event_type=EventType.ADMISSION,
                timestamp=base_time,
                description="入院",
                source=EventSource.EMR,
            ),
            ClinicalEvent(
                event_type=EventType.DIAGNOSIS,
                timestamp=base_time + timedelta(hours=2),
                description="诊断",
                source=EventSource.EMR,
            ),
        ]

        builder = TimelineBuilder(events=events)
        sorted_events = builder.get_event_sequence()

        assert sorted_events[0].event_type == EventType.ADMISSION
        assert sorted_events[1].event_type == EventType.DIAGNOSIS
        assert sorted_events[2].event_type == EventType.DISCHARGE

    def test_deduplicate_events(self):
        """测试事件去重"""
        base_time = datetime(2024, 1, 15, 10, 0)

        events = [
            ClinicalEvent(
                event_type=EventType.ADMISSION,
                timestamp=base_time,
                description="入院",
                source=EventSource.EMR,
            ),
            # 重复事件
            ClinicalEvent(
                event_type=EventType.ADMISSION,
                timestamp=base_time,
                description="入院",
                source=EventSource.EMR,
            ),
            ClinicalEvent(
                event_type=EventType.DIAGNOSIS,
                timestamp=base_time + timedelta(hours=1),
                description="诊断",
                source=EventSource.EMR,
            ),
        ]

        builder = TimelineBuilder(events=events)
        deduplicated = builder._deduplicate(events)

        # 应该只有2个事件（去掉了1个重复）
        assert len(deduplicated) == 2

    def test_merge_adjacent_events(self):
        """测试合并相邻同类事件"""
        base_time = datetime(2024, 1, 15, 10, 0)

        events = [
            ClinicalEvent(
                event_type=EventType.MEDICATION,
                timestamp=base_time,
                description="用药：头孢",
                source=EventSource.HIS,
            ),
            # 相邻同类事件（3分钟内），应该合并
            ClinicalEvent(
                event_type=EventType.MEDICATION,
                timestamp=base_time + timedelta(minutes=2),
                description="用药：头孢",
                source=EventSource.HIS,
            ),
        ]

        builder = TimelineBuilder(events=events)
        merged = builder._merge_adjacent_events(events)

        # 合并后应该只剩1个事件
        assert len(merged) == 1

    def test_get_phase_boundaries(self):
        """测试获取阶段边界"""
        base_time = datetime(2024, 1, 15, 10, 0)

        events = [
            ClinicalEvent(
                event_type=EventType.ADMISSION,
                timestamp=base_time,
                description="入院",
                source=EventSource.EMR,
            ),
            ClinicalEvent(
                event_type=EventType.DISCHARGE,
                timestamp=base_time + timedelta(hours=48),
                description="出院",
                source=EventSource.EMR,
            ),
        ]

        builder = TimelineBuilder(events=events)
        phases = builder.get_phase_boundaries()

        assert "入院" in phases
        assert "在院" in phases
        assert "出院" in phases

    def test_get_events_by_phase(self):
        """测试按阶段获取事件"""
        base_time = datetime(2024, 1, 15, 10, 0)

        events = [
            ClinicalEvent(
                event_type=EventType.ADMISSION,
                timestamp=base_time,
                description="入院",
                source=EventSource.EMR,
            ),
            ClinicalEvent(
                event_type=EventType.DIAGNOSIS,
                timestamp=base_time + timedelta(hours=24),
                description="诊断",
                source=EventSource.EMR,
            ),
            ClinicalEvent(
                event_type=EventType.DISCHARGE,
                timestamp=base_time + timedelta(hours=48),
                description="出院",
                source=EventSource.EMR,
            ),
        ]

        builder = TimelineBuilder(events=events)
        phases = builder.get_events_by_phase()

        assert len(phases["入院"]) >= 1
        assert len(phases["出院"]) >= 1

    def test_get_event_types_distribution(self):
        """测试事件类型分布统计"""
        base_time = datetime(2024, 1, 15, 10, 0)

        events = [
            ClinicalEvent(
                event_type=EventType.ADMISSION,
                timestamp=base_time,
                description="入院",
                source=EventSource.EMR,
            ),
            ClinicalEvent(
                event_type=EventType.DIAGNOSIS,
                timestamp=base_time + timedelta(hours=1),
                description="诊断",
                source=EventSource.EMR,
            ),
            ClinicalEvent(
                event_type=EventType.DIAGNOSIS,
                timestamp=base_time + timedelta(hours=2),
                description="诊断2",
                source=EventSource.EMR,
            ),
        ]

        builder = TimelineBuilder(events=events)
        distribution = builder.get_event_types_distribution()

        assert distribution[EventType.ADMISSION] == 1
        assert distribution[EventType.DIAGNOSIS] == 2

    def test_get_duration_summary(self):
        """测试时长汇总"""
        base_time = datetime(2024, 1, 15, 10, 0)

        events = [
            ClinicalEvent(
                event_type=EventType.ADMISSION,
                timestamp=base_time,
                description="入院",
                source=EventSource.EMR,
            ),
            ClinicalEvent(
                event_type=EventType.DISCHARGE,
                timestamp=base_time + timedelta(hours=48),
                description="出院",
                source=EventSource.EMR,
            ),
        ]

        builder = TimelineBuilder(events=events)
        summary = builder.get_duration_summary()

        assert "入院" in summary
        assert "在院" in summary
        assert "出院" in summary

    def test_to_timeline(self):
        """测试转换为Timeline对象"""
        base_time = datetime(2024, 1, 15, 10, 0)

        events = [
            ClinicalEvent(
                event_type=EventType.ADMISSION,
                timestamp=base_time,
                description="入院",
                source=EventSource.EMR,
            ),
        ]

        builder = TimelineBuilder(events=events)
        timeline = builder.to_timeline()

        assert isinstance(timeline, Timeline)
        assert len(timeline.events) == 1
        assert timeline.start_time == base_time


class TestTimelineVisualization:
    """TimelineVisualization类测试"""

    def test_render_empty_timeline(self):
        """测试渲染空时间线"""
        timeline = Timeline(events=[])
        viz = TimelineVisualization(timeline)

        result = viz.render()
        assert "时间线为空" in result

    def test_render_compact_empty(self):
        """测试紧凑渲染空时间线"""
        timeline = Timeline(events=[])
        viz = TimelineVisualization(timeline)

        result = viz.render_compact()
        assert "时间线为空" in result

    def test_render_compact_with_events(self):
        """测试紧凑渲染带事件时间线"""
        base_time = datetime(2024, 1, 15, 10, 0)

        events = [
            ClinicalEvent(
                event_type=EventType.ADMISSION,
                timestamp=base_time,
                description="入院",
                source=EventSource.EMR,
            ),
            ClinicalEvent(
                event_type=EventType.DISCHARGE,
                timestamp=base_time + timedelta(hours=24),
                description="出院",
                source=EventSource.EMR,
            ),
        ]

        timeline = Timeline(events=events)
        viz = TimelineVisualization(timeline)

        result = viz.render_compact()
        assert "入院" in result
        assert "出院" in result


class TestBuildTimelineFromEvents:
    """build_timeline_from_events便捷函数测试"""

    def test_build_timeline_empty(self):
        """测试空事件列表"""
        timeline = build_timeline_from_events([])

        assert timeline.events == []

    def test_build_timeline_with_events(self):
        """测试带事件的时间线构建"""
        base_time = datetime(2024, 1, 15, 10, 0)

        events = [
            ClinicalEvent(
                event_type=EventType.ADMISSION,
                timestamp=base_time,
                description="入院",
                source=EventSource.EMR,
            ),
        ]

        timeline = build_timeline_from_events(events)

        assert len(timeline.events) == 1
        assert timeline.start_time == base_time
