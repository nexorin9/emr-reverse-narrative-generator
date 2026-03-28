"""
核心数据模型定义
MedicalRecord、ClinicalEvent、Timeline、ReverseNarrative、DiffResult
"""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Optional


class EventType(str, Enum):
    """临床事件类型枚举"""
    ADMISSION = "入院"           # 入院记录
    DIAGNOSIS = "诊断"           # 诊断
    LAB_RESULT = "检验结果"       # 检验/检查结果
    ORDER = "医嘱"               # 医嘱
    NURSING = "护理记录"         # 护理记录
    DISCHARGE = "出院"           # 出院
    MEDICATION = "用药"          # 用药记录
    PROCEDURE = "手术/操作"      # 手术或操作
    VITAL_SIGNS = "生命体征"     # 生命体征记录
    NOTES = "病程记录"           # 病程记录


class EventSource(str, Enum):
    """事件来源枚举"""
    HIS = "HIS系统"
    EMR = "电子病历"
    LIS = "检验系统"
    RIS = "影像系统"
    PACS = "PACS系统"
    NURSING = "护理系统"
    MANUAL = "手工录入"
    UNKNOWN = "未知"


class ConfidenceLevel(str, Enum):
    """置信度等级"""
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


@dataclass
class ClinicalEvent:
    """
    临床事件数据类

    Attributes:
        event_type: 事件类型
        timestamp: 事件时间
        description: 事件描述
        source: 事件来源系统
        content: 事件详细内容
        actor: 执行人（医生/护士等）
        tags: 标签列表
    """
    event_type: EventType
    timestamp: datetime
    description: str
    source: EventSource = EventSource.UNKNOWN
    content: str = ""
    actor: Optional[str] = None
    tags: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "event_type": self.event_type.value,
            "timestamp": self.timestamp.isoformat(),
            "description": self.description,
            "source": self.source.value,
            "content": self.content,
            "actor": self.actor,
            "tags": self.tags,
        }


@dataclass
class MedicalRecord:
    """
    病历数据类

    Attributes:
        patient_id: 患者ID
        admission_time: 入院时间
        discharge_time: 出院时间
        diagnosis: 主要诊断
        secondary_diagnoses: 次要诊断列表
        events: 临床事件列表
        original_text: 原始病历文本
        department: 科室
        discharge_outcome: 出院结局
    """
    patient_id: str
    admission_time: datetime
    discharge_time: datetime
    diagnosis: str
    events: list[ClinicalEvent] = field(default_factory=list)
    original_text: str = ""
    department: Optional[str] = None
    secondary_diagnoses: list[str] = field(default_factory=list)
    discharge_outcome: str = ""  # 治愈、好转、未愈、死亡等

    def to_dict(self) -> dict:
        return {
            "patient_id": self.patient_id,
            "admission_time": self.admission_time.isoformat(),
            "discharge_time": self.discharge_time.isoformat(),
            "diagnosis": self.diagnosis,
            "secondary_diagnoses": self.secondary_diagnoses,
            "events": [e.to_dict() for e in self.events],
            "original_text": self.original_text,
            "department": self.department,
            "discharge_outcome": self.discharge_outcome,
        }


@dataclass
class Timeline:
    """
    时间线数据类

    Attributes:
        events: 事件序列（按时间排序）
        start_time: 时间线起点
        end_time: 时间线终点
        phases: 阶段划分（入院/在院/出院）
    """
    events: list[ClinicalEvent] = field(default_factory=list)
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None
    phases: dict[str, tuple[datetime, datetime]] = field(default_factory=dict)
    # phases: {"入院": (start, end), "在院": (start, end), "出院": (start, end)}

    def get_event_sequence(self) -> list[ClinicalEvent]:
        """返回标准化事件列表（已排序）"""
        return sorted(self.events, key=lambda e: e.timestamp)

    def get_phase_boundaries(self) -> dict[str, tuple[datetime, datetime]]:
        """识别入院/在院/出院三个阶段"""
        if not self.events:
            return {}

        sorted_events = self.get_event_sequence()
        if len(sorted_events) < 2:
            return self.phases

        total_duration = (sorted_events[-1].timestamp - sorted_events[0].timestamp).total_seconds()
        admission_duration = total_duration * 0.1  # 入院阶段占10%
        discharge_duration = total_duration * 0.1   # 出院阶段占10%

        t0 = sorted_events[0].timestamp
        t1 = t0 + timedelta(seconds=admission_duration)
        t2 = sorted_events[-1].timestamp - timedelta(seconds=discharge_duration)
        t3 = sorted_events[-1].timestamp

        self.phases = {
            "入院": (t0, t1),
            "在院": (t1, t2),
            "出院": (t2, t3),
        }
        return self.phases

    def to_dict(self) -> dict:
        return {
            "events": [e.to_dict() for e in self.events],
            "start_time": self.start_time.isoformat() if self.start_time else None,
            "end_time": self.end_time.isoformat() if self.end_time else None,
            "phases": {k: (v[0].isoformat(), v[1].isoformat()) for k, v in self.phases.items()},
        }


@dataclass
class ReverseNarrative:
    """
    逆向叙事数据类

    Attributes:
        generated_text: 生成的逆向叙事文本
        basis: 依据（哪些结局/线索推导出该叙事）
        confidence: 置信度（0-1）
        evidence_items: 支撑证据列表
        model_used: 使用的模型
        generated_at: 生成时间
    """
    generated_text: str
    basis: list[str] = field(default_factory=list)
    confidence: float = 0.0
    evidence_items: list[str] = field(default_factory=list)
    model_used: Optional[str] = None
    generated_at: datetime = field(default_factory=datetime.now)

    def get_confidence_level(self) -> ConfidenceLevel:
        """返回置信度等级"""
        if self.confidence >= 0.8:
            return ConfidenceLevel.HIGH
        elif self.confidence >= 0.5:
            return ConfidenceLevel.MEDIUM
        else:
            return ConfidenceLevel.LOW

    def to_dict(self) -> dict:
        return {
            "generated_text": self.generated_text,
            "basis": self.basis,
            "confidence": self.confidence,
            "confidence_level": self.get_confidence_level().value,
            "evidence_items": self.evidence_items,
            "model_used": self.model_used,
            "generated_at": self.generated_at.isoformat(),
        }


@dataclass
class OmissionDetail:
    """
    遗漏线索详情

    Attributes:
        description: 遗漏描述
        location: 位置（原始文本中的位置）
        line_number: 行号
        char_range: 字符范围
        confidence: 置信度（0-1）
        category: 类别（时间线遗漏、诊断遗漏、用药遗漏等）
    """
    description: str
    location: str = ""  # 在原始文本中的位置描述
    line_number: Optional[int] = None
    char_range: tuple[int, int] = (0, 0)
    confidence: float = 0.0
    category: str = "general"  # 时间线遗漏、诊断遗漏、用药遗漏等


@dataclass
class DiffResult:
    """
    差异结果数据类

    Attributes:
        omissions: 遗漏线索列表
        original_vs_reverse: 原始叙事 vs 逆向叙事对比
        forward_narrative: 正向叙事（原始病历）
        reverse_narrative: 逆向叙事
        overall_confidence: 整体置信度
    """
    omissions: list[OmissionDetail] = field(default_factory=list)
    forward_narrative: str = ""
    reverse_narrative: str = ""
    overall_confidence: float = 0.0

    def get_high_confidence_omissions(self, threshold: float = 0.7) -> list[OmissionDetail]:
        """返回高置信度遗漏线索"""
        return [o for o in self.omissions if o.confidence >= threshold]

    def to_dict(self) -> dict:
        return {
            "omissions": [
                {
                    "description": o.description,
                    "location": o.location,
                    "line_number": o.line_number,
                    "char_range": o.char_range,
                    "confidence": o.confidence,
                    "category": o.category,
                }
                for o in self.omissions
            ],
            "forward_narrative": self.forward_narrative,
            "reverse_narrative": self.reverse_narrative,
            "overall_confidence": self.overall_confidence,
        }


@dataclass
class AnalysisReport:
    """
    完整分析报告数据类

    Attributes:
        record: 原始病历
        timeline: 构建的时间线
        reverse_narrative: 逆向叙事
        diff_result: 差异结果
        suggestions: 综合建议
        processing_time: 处理耗时（秒）
        report_id: 报告ID
        created_at: 创建时间
    """
    record: MedicalRecord
    timeline: Timeline
    reverse_narrative: ReverseNarrative
    diff_result: DiffResult
    suggestions: list[str] = field(default_factory=list)
    processing_time: float = 0.0
    report_id: Optional[str] = None
    created_at: datetime = field(default_factory=datetime.now)

    def to_dict(self) -> dict:
        return {
            "record": self.record.to_dict(),
            "timeline": self.timeline.to_dict(),
            "reverse_narrative": self.reverse_narrative.to_dict(),
            "diff_result": self.diff_result.to_dict(),
            "suggestions": self.suggestions,
            "processing_time": self.processing_time,
            "report_id": self.report_id,
            "created_at": self.created_at.isoformat(),
        }


# 辅助函数
def from_dict_to_clinical_event(data: dict) -> ClinicalEvent:
    """从字典创建 ClinicalEvent 对象"""
    return ClinicalEvent(
        event_type=EventType(data.get("event_type", "未知")),
        timestamp=datetime.fromisoformat(data["timestamp"]) if isinstance(data.get("timestamp"), str) else data["timestamp"],
        description=data.get("description", ""),
        source=EventSource(data.get("source", "未知")),
        content=data.get("content", ""),
        actor=data.get("actor"),
        tags=data.get("tags", []),
    )


def from_dict_to_medical_record(data: dict) -> MedicalRecord:
    """从字典创建 MedicalRecord 对象"""
    events = [from_dict_to_clinical_event(e) for e in data.get("events", [])]
    return MedicalRecord(
        patient_id=data["patient_id"],
        admission_time=datetime.fromisoformat(data["admission_time"]) if isinstance(data.get("admission_time"), str) else data["admission_time"],
        discharge_time=datetime.fromisoformat(data["discharge_time"]) if isinstance(data.get("discharge_time"), str) else data["discharge_time"],
        diagnosis=data.get("diagnosis", ""),
        secondary_diagnoses=data.get("secondary_diagnoses", []),
        events=events,
        original_text=data.get("original_text", ""),
        department=data.get("department"),
        discharge_outcome=data.get("discharge_outcome", ""),
    )


# timedelta 需要导入，但上面用到了
from datetime import timedelta
