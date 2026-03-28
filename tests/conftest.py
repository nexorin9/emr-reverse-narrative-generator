"""
conftest.py - pytest配置和共享fixtures
"""

import sys
from pathlib import Path
from datetime import datetime, timedelta

# 添加src目录到Python路径
src_path = Path(__file__).parent.parent / "src"
sys.path.insert(0, str(src_path))

from src.models import (
    MedicalRecord,
    ClinicalEvent,
    Timeline,
    ReverseNarrative,
    DiffResult,
    OmissionDetail,
    EventType,
    EventSource,
)


def mock_medical_record(
    patient_id: str = "TEST001",
    admission_days_ago: int = 7,
    discharge_days_ago: int = 0,
) -> MedicalRecord:
    """
    创建测试用病历数据

    Args:
        patient_id: 患者ID
        admission_days_ago: 入院时间（多少天前）
        discharge_days_ago: 出院时间（多少天前）

    Returns:
        MedicalRecord: 测试用病历对象
    """
    admission_time = datetime.now() - timedelta(days=admission_days_ago)
    discharge_time = datetime.now() - timedelta(days=discharge_days_ago)

    events = [
        ClinicalEvent(
            event_type=EventType.ADMISSION,
            timestamp=admission_time,
            description="患者入院",
            content="入院记录",
            source=EventSource.EMR,
        ),
        ClinicalEvent(
            event_type=EventType.DIAGNOSIS,
            timestamp=admission_time + timedelta(hours=2),
            description="入院诊断：急性支气管炎",
            content="急性支气管炎",
            source=EventSource.EMR,
            tags=["入院诊断"],
        ),
        ClinicalEvent(
            event_type=EventType.LAB_RESULT,
            timestamp=admission_time + timedelta(hours=3),
            description="血常规检查",
            content="白细胞计数：12.5",
            source=EventSource.LIS,
            tags=["检验", "血常规"],
        ),
        ClinicalEvent(
            event_type=EventType.ORDER,
            timestamp=admission_time + timedelta(hours=4),
            description="长期医嘱下达",
            content="头孢曲松 2g 静脉滴注 QD",
            source=EventSource.HIS,
            tags=["长期医嘱", "抗生素"],
        ),
        ClinicalEvent(
            event_type=EventType.MEDICATION,
            timestamp=admission_time + timedelta(hours=5),
            description="用药：头孢曲松 2g",
            content="头孢曲松 2g 静脉滴注",
            source=EventSource.HIS,
            tags=["用药", "抗生素"],
        ),
        ClinicalEvent(
            event_type=EventType.VITAL_SIGNS,
            timestamp=admission_time + timedelta(hours=6),
            description="体温：38.5℃",
            content="体温: 38.5",
            source=EventSource.EMR,
            tags=["生命体征", "体温"],
        ),
        ClinicalEvent(
            event_type=EventType.DISCHARGE,
            timestamp=discharge_time,
            description="患者出院",
            content="出院小结",
            source=EventSource.EMR,
        ),
    ]

    record_text = f"""
患者ID：{patient_id}
入院时间：{admission_time.strftime('%Y年%m月%d日')}
出院时间：{discharge_time.strftime('%Y年%m月%d日')}
科室：内科

主诉：咳嗽咳痰3天，发热2天。

入院诊断：急性支气管炎

诊疗经过：
入院后完善相关检查，血常规示白细胞计数升高，考虑细菌感染，予以抗感染治疗。

出院诊断：急性支气管炎

出院情况：治愈

住院天数：{admission_days_ago - discharge_days_ago}天
"""

    return MedicalRecord(
        patient_id=patient_id,
        admission_time=admission_time,
        discharge_time=discharge_time,
        diagnosis="急性支气管炎",
        events=events,
        original_text=record_text,
        department="内科",
        discharge_outcome="治愈",
    )


def mock_timeline(events: list[ClinicalEvent] = None) -> Timeline:
    """
    创建测试用时间线

    Args:
        events: 事件列表（如果不提供则使用默认事件）

    Returns:
        Timeline: 测试用时间线对象
    """
    if events is None:
        record = mock_medical_record()
        events = record.events

    return Timeline(
        events=events,
        start_time=events[0].timestamp if events else None,
        end_time=events[-1].timestamp if events else None,
    )


def mock_reverse_narrative(
    text: str = None,
    confidence: float = 0.75,
) -> ReverseNarrative:
    """
    创建测试用逆向叙事

    Args:
        text: 逆向叙事文本
        confidence: 置信度

    Returns:
        ReverseNarrative: 测试用逆向叙事对象
    """
    if text is None:
        text = """
患者因"咳嗽咳痰3天，发热2天"入院。

入院后检查发现血常规白细胞升高，提示细菌感染。

根据临床表现和实验室检查，考虑急性支气管炎，予以抗感染治疗。

治疗后患者症状改善，治愈出院。
"""

    return ReverseNarrative(
        generated_text=text,
        basis=["咳嗽", "发热", "白细胞升高", "治愈出院"],
        confidence=confidence,
        evidence_items=[
            "血常规白细胞计数升高",
            "抗感染治疗后症状改善",
            "出院时无发热",
        ],
        model_used="gpt-4",
        generated_at=datetime.now(),
    )


def mock_diff_result(
    omissions: list[OmissionDetail] = None,
    overall_confidence: float = 0.65,
) -> DiffResult:
    """
    创建测试用差异结果

    Args:
        omissions: 遗漏线索列表
        overall_confidence: 整体置信度

    Returns:
        DiffResult: 测试用差异结果对象
    """
    if omissions is None:
        omissions = [
            OmissionDetail(
                description='逆向叙事提及"抗感染治疗"，但原始病历未明确记录具体药物',
                location="诊疗经过段落",
                line_number=8,
                confidence=0.75,
                category="用药",
            ),
            OmissionDetail(
                description='逆向叙事提及"出院时无发热"，但原始病历未明确记录出院时体温',
                location="出院情况段落",
                line_number=12,
                confidence=0.60,
                category="生命体征",
            ),
        ]

    return DiffResult(
        omissions=omissions,
        forward_narrative="原始病历文本...",
        reverse_narrative="逆向叙事文本...",
        overall_confidence=overall_confidence,
    )
