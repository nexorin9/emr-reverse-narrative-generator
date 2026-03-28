"""
病历文本解析器
从原始病历文本中提取临床事件，支持正则提取和LLM辅助提取
"""

import re
import hashlib
from abc import ABC, abstractmethod
from datetime import datetime, timedelta
from typing import Optional
from functools import lru_cache

from .models import (
    ClinicalEvent,
    EventType,
    EventSource,
    MedicalRecord,
)


# ============== LRU缓存装饰器 ==============

def _compute_text_hash(text: str) -> str:
    """计算文本的MD5哈希"""
    return hashlib.md5(text.encode('utf-8')).hexdigest()


# 使用特殊的标记值表示"解析失败"，区分于None（表示"未尝试"）
_PARSE_FAILED = object()


@lru_cache(maxsize=128)
def _cached_basic_parse(text_hash: str, text: str) -> dict:
    """
    缓存的基础解析结果

    Args:
        text_hash: 文本的MD5哈希
        text: 原始文本

    Returns:
        包含关键字段提取结果的字典
    """
    result = {}

    # 提取患者ID（失败时使用UNKNOWN）
    patient_id_match = re.search(r"患者ID[：:]\s*([A-Za-z0-9_-]+)", text)
    result["patient_id"] = patient_id_match.group(1) if patient_id_match else "UNKNOWN"

    # 提取入院/出院时间（使用PARSE_FAILED标记失败）
    admission_pattern = r"入院[时日期：:]\s*(\d{4}年\d{1,2}月\d{1,2}日(?:\d{1,2}时?)?|\d{4}-\d{2}-\d{2})"
    admission_match = re.search(admission_pattern, text)
    if admission_match:
        try:
            date_str = admission_match.group(1)
            if "年" in date_str:
                # 中文格式：2024年3月15日
                result["admission_time"] = datetime.strptime(
                    date_str.split("日")[0].replace("年", "-").replace("月", "-"),
                    "%Y-%m-%d"
                )
            else:
                # 数字格式：2024-03-15
                result["admission_time"] = datetime.strptime(date_str.split(" ")[0], "%Y-%m-%d")
        except (ValueError, IndexError):
            result["admission_time"] = _PARSE_FAILED
    else:
        result["admission_time"] = _PARSE_FAILED

    discharge_pattern = r"出院[时日期：:]\s*(\d{4}年\d{1,2}月\d{1,2}日(?:\d{1,2}时?)?|\d{4}-\d{2}-\d{2})"
    discharge_match = re.search(discharge_pattern, text)
    if discharge_match:
        try:
            date_str = discharge_match.group(1)
            if "年" in date_str:
                result["discharge_time"] = datetime.strptime(
                    date_str.split("日")[0].replace("年", "-").replace("月", "-"),
                    "%Y-%m-%d"
                )
            else:
                result["discharge_time"] = datetime.strptime(date_str.split(" ")[0], "%Y-%m-%d")
        except (ValueError, IndexError):
            result["discharge_time"] = _PARSE_FAILED
    else:
        result["discharge_time"] = _PARSE_FAILED

    # 提取诊断
    diagnosis = ""
    diag_patterns = [
        r"主要诊断[：:]\s*(.+?)(?=\n|$)",
        r"出院诊断[：:]\s*(.+?)(?=\n|[（])",
        r"入院诊断[：:]\s*(.+?)(?=\n|$)",
    ]
    for pattern in diag_patterns:
        diag_match = re.search(pattern, text)
        if diag_match:
            diagnosis = diag_match.group(1).strip()
            break
    result["diagnosis"] = diagnosis

    # 提取科室
    dept_pattern = r"科室[：:]\s*([\u4e00-\u9fa5]+)"
    dept_match = re.search(dept_pattern, text)
    result["department"] = dept_match.group(1) if dept_match else None

    # 提取出院结局
    outcome_patterns = [
        r"出院[情况结局]：\s*([治愈好转未愈死亡自动出院]+)",
        r"治疗[结果效果]：\s*([治愈好转未愈死亡]+)",
    ]
    for pattern in outcome_patterns:
        outcome_match = re.search(pattern, text)
        if outcome_match:
            result["discharge_outcome"] = outcome_match.group(1)
            break
    else:
        result["discharge_outcome"] = ""

    return result


class ClinicalEventParser(ABC):
    """临床事件解析器基类"""

    def __init__(self):
        self.events: list[ClinicalEvent] = []

    @abstractmethod
    def parse(self, text: str, base_time: Optional[datetime] = None) -> list[ClinicalEvent]:
        """解析文本提取事件"""
        pass

    def _create_event(
        self,
        event_type: EventType,
        timestamp: datetime,
        description: str,
        content: str = "",
        source: EventSource = EventSource.EMR,
        actor: Optional[str] = None,
        tags: Optional[list[str]] = None,
    ) -> ClinicalEvent:
        """创建临床事件辅助方法"""
        return ClinicalEvent(
            event_type=event_type,
            timestamp=timestamp,
            description=description,
            content=content,
            source=source,
            actor=actor,
            tags=tags or [],
        )

    def _parse_datetime(self, time_str: str, base_time: Optional[datetime] = None) -> Optional[datetime]:
        """解析时间字符串为datetime对象"""
        if not time_str:
            return base_time

        # 多种时间格式支持
        formats = [
            "%Y年%m月%d日%H时%M分",
            "%Y年%m月%d日%H时",
            "%Y年%m月%d日",
            "%Y-%m-%d %H:%M:%S",
            "%Y-%m-%d %H:%M",
            "%Y-%m-%d",
            "%m月%d日%H时%M分",
            "%m月%d日",
        ]

        for fmt in formats:
            try:
                return datetime.strptime(time_str.strip(), fmt)
            except ValueError:
                continue

        # 相对时间处理
        relative_pattern = r"(\d+)(分钟|小时|天)前"
        match = re.search(relative_pattern, time_str)
        if match and base_time:
            value = int(match.group(1))
            unit = match.group(2)
            if unit == "分钟":
                return base_time - timedelta(minutes=value)
            elif unit == "小时":
                return base_time - timedelta(hours=value)
            elif unit == "天":
                return base_time - timedelta(days=value)

        return base_time

    def _extract_time_from_context(self, text: str, keyword: str, base_time: Optional[datetime] = None) -> Optional[datetime]:
        """从上下文中提取相关时间"""
        pattern = rf"{keyword}[：:]?\s*(\d{{4}}年\d{{1,2}}月\d{{1,2}}日(?:\d{{1,2}}时(?:\d{{1,2}}分?)?)?|\d{{4}}-\d{{2}}-\d{{2}}(?:[ T]\d{{2}}:\d{{2}}(?::\d{{2}})?)?)"
        match = re.search(pattern, text)
        if match:
            return self._parse_datetime(match.group(1), base_time)
        return base_time


class AdmissionRecordParser(ClinicalEventParser):
    """入院记录解析器"""

    def parse(self, text: str, base_time: Optional[datetime] = None) -> list[ClinicalEvent]:
        """从入院记录中提取事件"""
        events = []

        # 提取入院时间
        admission_pattern = r"入院[时日期：:]\s*(\d{4}年\d{1,2}月\d{1,2}日(?:\d{1,2}时(?:\d{1,2}分?)?)?|\d{4}-\d{2}-\d{2}(?:[ T]\d{2}:\d{2}})?)"
        admission_match = re.search(admission_pattern, text)
        admission_time = self._parse_datetime(admission_match.group(1) if admission_match else "", base_time)

        if admission_time:
            admission_event = self._create_event(
                event_type=EventType.ADMISSION,
                timestamp=admission_time,
                description="患者入院",
                content=admission_match.group(0) if admission_match else "入院",
                source=EventSource.EMR,
            )
            events.append(admission_event)

        # 提取入院原因/主诉
        chief_complaint_pattern = r"主诉[：:]\s*(.+?)(?=\n|入院|$)"
        complaint_match = re.search(chief_complaint_pattern, text)
        if complaint_match:
            # 主诉本身可以作为一个事件标记
            complaint_event = self._create_event(
                event_type=EventType.NOTES,
                timestamp=admission_time or datetime.now(),
                description=f"主诉：{complaint_match.group(1).strip()}",
                content=complaint_match.group(1).strip(),
                source=EventSource.EMR,
                tags=["主诉"],
            )
            events.append(complaint_event)

        # 提取入院诊断
        admission_diag_pattern = r"入院[诊断病房][：:]\s*(.+?)(?=\n|出院|$)"
        diag_match = re.search(admission_diag_pattern, text)
        if diag_match:
            diag_event = self._create_event(
                event_type=EventType.DIAGNOSIS,
                timestamp=admission_time or datetime.now(),
                description=f"入院诊断：{diag_match.group(1).strip()}",
                content=diag_match.group(1).strip(),
                source=EventSource.EMR,
                tags=["入院诊断"],
            )
            events.append(diag_event)

        return events


class DiagnosisParser(ClinicalEventParser):
    """诊断解析器"""

    def parse(self, text: str, base_time: Optional[datetime] = None) -> list[ClinicalEvent]:
        """从文本中提取诊断事件"""
        events = []

        # 主要诊断
        main_diag_patterns = [
            r"主要诊断[：:]\s*(.+?)(?=\n|$)",
            r"出院诊断[（诊断]?[：:]\s*(.+?)(?=\n|[（])",
            r"西医诊断[：:]\s*(.+?)(?=\n|$)",
            r"中医诊断[：:]\s*(.+?)(?=\n|$)",
        ]

        for pattern in main_diag_patterns:
            match = re.search(pattern, text)
            if match:
                diag_text = match.group(1).strip()
                # 处理多诊断情况（用分号或顿号分隔）
                diagnoses = re.split(r"[；;、]", diag_text)
                for i, diag in enumerate(diagnoses):
                    diag = diag.strip()
                    if diag:
                        diag_time = base_time or datetime.now()
                        if i > 0:
                            diag_time = diag_time + timedelta(hours=i)

                        diag_event = self._create_event(
                            event_type=EventType.DIAGNOSIS,
                            timestamp=diag_time,
                            description=f"诊断：{diag}",
                            content=diag,
                            source=EventSource.EMR,
                            tags=["主要诊断"] if i == 0 else ["次要诊断"],
                        )
                        events.append(diag_event)
                break

        # 诊断时间（在入院记录中）
        diag_time_pattern = r"诊断[时日期：:]\s*(\d{4}年\d{1,2}月\d{1,2}日(?:\d{1,2}时?)?)"
        diag_time_match = re.search(diag_time_pattern, text)
        if diag_time_match:
            diag_time = self._parse_datetime(diag_time_match.group(1), base_time)
            if diag_time and events:
                # 更新第一个诊断事件的时间
                events[0].timestamp = diag_time

        return events


class LabResultParser(ClinicalEventParser):
    """检验结果解析器"""

    def parse(self, text: str, base_time: Optional[datetime] = None) -> list[ClinicalEvent]:
        """从文本中提取检验结果事件"""
        events = []

        # 检验项目模式
        lab_patterns = [
            # 血常规
            r"(?:血常规|血液分析)[^\n]*",
            # 生化指标
            r"(?:肝功能|肾功能|血脂|血糖|电解质)[^\n]*",
            # 特定检验
            r"(?:尿常规|便常规|凝血功能|血型|感染指标)[^\n]*",
        ]

        all_lab_text = ""
        for pattern in lab_patterns:
            matches = re.findall(pattern, text)
            all_lab_text += "\n".join(matches) + "\n"

        if all_lab_text.strip():
            lab_time = base_time or datetime.now()
            lab_event = self._create_event(
                event_type=EventType.LAB_RESULT,
                timestamp=lab_time,
                description="检验结果记录",
                content=all_lab_text.strip(),
                source=EventSource.LIS,
                tags=["检验"],
            )
            events.append(lab_event)

        # 更详细地提取各项检验指标
        detailed_patterns = [
            (r"白细胞计数[：:]\s*([\d.]+)", "白细胞计数"),
            (r"红细胞计数[：:]\s*([\d.]+)", "红细胞计数"),
            (r"血红蛋白[：:]\s*([\d.]+)", "血红蛋白"),
            (r"血小板计数[：:]\s*([\d.]+)", "血小板计数"),
            (r"谷丙转氨酶[：:]\s*([\d.]+)", "谷丙转氨酶"),
            (r"谷草转氨酶[：:]\s*([\d.]+)", "谷草转氨酶"),
            (r"肌酐[：:]\s*([\d.]+)", "肌酐"),
            (r"尿素氮[：:]\s*([\d.]+)", "尿素氮"),
            (r"空腹血糖[：:]\s*([\d.]+)", "空腹血糖"),
            (r"总胆固醇[：:]\s*([\d.]+)", "总胆固醇"),
            (r"甘油三酯[：:]\s*([\d.]+)", "甘油三酯"),
        ]

        for pattern, name in detailed_patterns:
            match = re.search(pattern, text)
            if match:
                value = match.group(1)
                lab_detail_event = self._create_event(
                    event_type=EventType.LAB_RESULT,
                    timestamp=base_time or datetime.now(),
                    description=f"{name}：{value}",
                    content=f"{name}: {value}",
                    source=EventSource.LIS,
                    tags=["检验指标", name],
                )
                events.append(lab_detail_event)

        return events


class OrderParser(ClinicalEventParser):
    """医嘱解析器"""

    def parse(self, text: str, base_time: Optional[datetime] = None) -> list[ClinicalEvent]:
        """从文本中提取医嘱事件"""
        events = []

        # 长期医嘱
        long_term_pattern = r"长期医嘱[：:]?\s*\n((?:.+?\n)*?)(?=临时医嘱|出院|$)"
        long_term_match = re.search(long_term_pattern, text, re.IGNORECASE)
        if long_term_match:
            order_text = long_term_match.group(1).strip()
            order_time = base_time or datetime.now()

            order_event = self._create_event(
                event_type=EventType.ORDER,
                timestamp=order_time,
                description="长期医嘱下达",
                content=order_text,
                source=EventSource.HIS,
                tags=["长期医嘱"],
            )
            events.append(order_event)

            # 解析具体用药
            med_patterns = [
                r"([\u4e00-\u9fa5]{2,4})(?:片|胶囊|注射液|针|口服液|颗粒|膏)[^\d]*(\d+(?:\.\d+)?(?:g|mg|ml|单位|万单位|iu)?(?:\/\d+)?(?:\d+)?(?:次|日|天|小时)?)",
                r"([\u4e00-\u9fa5]{2,4})\s*(\d+(?:\.\d+)?(?:g|mg|ml|单位))",
            ]

            for med_pat in med_patterns:
                med_matches = re.findall(med_pat, order_text)
                for med_name, dosage in med_matches:
                    med_event = self._create_event(
                        event_type=EventType.MEDICATION,
                        timestamp=order_time,
                        description=f"用药：{med_name} {dosage}",
                        content=f"{med_name} {dosage}",
                        source=EventSource.HIS,
                        tags=["用药", med_name],
                    )
                    events.append(med_event)

        # 临时医嘱
        temp_order_pattern = r"临时医嘱[：:][^\n]*\n((?:.+?\n)*?)(?=长期医嘱|出院|$)"
        temp_order_match = re.search(temp_order_pattern, text, re.IGNORECASE)
        if temp_order_match:
            order_text = temp_order_match.group(1).strip()
            if order_text:
                order_time = base_time or datetime.now()
                temp_order_event = self._create_event(
                    event_type=EventType.ORDER,
                    timestamp=order_time,
                    description="临时医嘱下达",
                    content=order_text,
                    source=EventSource.HIS,
                    tags=["临时医嘱"],
                )
                events.append(temp_order_event)

        # 护理级别
        nursing_pattern = r"护理[级别常规：:]\s*([一二三特级甲乙丙丁\d级]+)"
        nursing_match = re.search(nursing_pattern, text)
        if nursing_match:
            nursing_level = nursing_match.group(1)
            nursing_event = self._create_event(
                event_type=EventType.NURSING,
                timestamp=base_time or datetime.now(),
                description=f"护理级别：{nursing_level}",
                content=nursing_level,
                source=EventSource.NURSING,
                tags=["护理级别"],
            )
            events.append(nursing_event)

        # 饮食医嘱
        diet_pattern = r"(?:饮食|膳食)[医嘱：:]\s*([\u4e00-\u9fa5]+)"
        diet_match = re.search(diet_pattern, text)
        if diet_match:
            diet_event = self._create_event(
                event_type=EventType.ORDER,
                timestamp=base_time or datetime.now(),
                description=f"饮食医嘱：{diet_match.group(1)}",
                content=diet_match.group(1),
                source=EventSource.HIS,
                tags=["饮食医嘱"],
            )
            events.append(diet_event)

        return events


class DischargeSummaryParser(ClinicalEventParser):
    """出院小结解析器"""

    def parse(self, text: str, base_time: Optional[datetime] = None) -> list[ClinicalEvent]:
        """从出院小结中提取事件"""
        events = []

        # 出院时间
        discharge_pattern = r"出院[时日期：:]\s*(\d{4}年\d{1,2}月\d{1,2}日(?:\d{1,2}时?)?|\d{4}-\d{2}-\d{2})"
        discharge_match = re.search(discharge_pattern, text)
        discharge_time = self._parse_datetime(discharge_match.group(1) if discharge_match else "", base_time)

        if discharge_time:
            discharge_event = self._create_event(
                event_type=EventType.DISCHARGE,
                timestamp=discharge_time,
                description="患者出院",
                content=discharge_match.group(0) if discharge_match else "出院",
                source=EventSource.EMR,
            )
            events.append(discharge_event)

        # 出院诊断
        discharge_diag_pattern = r"出院诊断[：:]\s*(.+?)(?=\n|出院|$)"
        diag_match = re.search(discharge_diag_pattern, text)
        if diag_match:
            diag_text = diag_match.group(1).strip()
            diagnoses = re.split(r"[；;、]", diag_text)
            for i, diag in enumerate(diagnoses):
                diag = diag.strip()
                if diag:
                    diag_time = discharge_time or datetime.now()
                    diag_event = self._create_event(
                        event_type=EventType.DIAGNOSIS,
                        timestamp=diag_time,
                        description=f"出院诊断：{diag}",
                        content=diag,
                        source=EventSource.EMR,
                        tags=["出院诊断"],
                    )
                    events.append(diag_event)

        # 出院结局
        outcome_patterns = [
            r"出院[情况结局]：\s*([治愈好转未愈死亡自动出院]+)",
            r"治疗[结果效果]：\s*([治愈好转未愈死亡]+)",
        ]
        for pattern in outcome_patterns:
            outcome_match = re.search(pattern, text)
            if outcome_match:
                outcome = outcome_match.group(1)
                outcome_event = self._create_event(
                    event_type=EventType.DISCHARGE,
                    timestamp=discharge_time or datetime.now(),
                    description=f"出院结局：{outcome}",
                    content=outcome,
                    source=EventSource.EMR,
                    tags=["出院结局"],
                )
                events.append(outcome_event)
                break

        # 住院天数
        days_pattern = r"住院[天数日]：\s*(\d+)"
        days_match = re.search(days_pattern, text)
        if days_match:
            days = int(days_match.group(1))
            days_event = self._create_event(
                event_type=EventType.DISCHARGE,
                timestamp=discharge_time or datetime.now(),
                description=f"住院天数：{days}天",
                content=f"{days}天",
                source=EventSource.EMR,
                tags=["住院天数"],
            )
            events.append(days_event)

        return events


class VitalSignsParser(ClinicalEventParser):
    """生命体征解析器"""

    def parse(self, text: str, base_time: Optional[datetime] = None) -> list[ClinicalEvent]:
        """从文本中提取生命体征事件"""
        events = []

        vital_patterns = [
            (r"体温[：:]\s*([\d.]+)℃", "体温"),
            (r"脉搏[：:]\s*(\d+)(?:次\/分)?", "脉搏"),
            (r"呼吸[：:]\s*(\d+)(?:次\/分)?", "呼吸"),
            (r"血压[：:]\s*(\d+)/(\d+)", "血压"),
            (r"心率[：:]\s*(\d+)(?:次\/分)?", "心率"),
            (r"血氧饱和度[：:]\s*([\d.]+)%", "血氧饱和度"),
            (r"体重[：:]\s*([\d.]+)kg", "体重"),
            (r"身高[：:]\s*([\d.]+)cm", "身高"),
        ]

        for pattern, vital_name in vital_patterns:
            match = re.search(pattern, text)
            if match:
                if vital_name == "血压":
                    value = f"{match.group(1)}/{match.group(2)}"
                else:
                    value = match.group(1)

                vital_event = self._create_event(
                    event_type=EventType.VITAL_SIGNS,
                    timestamp=base_time or datetime.now(),
                    description=f"{vital_name}：{value}",
                    content=f"{vital_name}: {value}",
                    source=EventSource.EMR,
                    tags=["生命体征", vital_name],
                )
                events.append(vital_event)

        return events


class ProcedureParser(ClinicalEventParser):
    """手术/操作解析器"""

    def parse(self, text: str, base_time: Optional[datetime] = None) -> list[ClinicalEvent]:
        """从文本中提取手术/操作事件"""
        events = []

        # 手术名称
        surgery_patterns = [
            r"(?:手术|操作|治疗)[名称方式：:]\s*([\u4e00-\u9fa5\d]+(?:术|操作|治疗))",
            r"行(手术|操作)[：:]\s*([\u4e00-\u9fa5]+)",
            r"于\d{4}年\d{1,2}月\d{1,2}日[行在]?\s*([\u4e00-\u9fa5]+(?:术|操作))",
        ]

        for pattern in surgery_patterns:
            matches = re.findall(pattern, text)
            for match in matches:
                surgery_name = match if isinstance(match, str) else match[-1]
                surgery_time = self._extract_time_from_context(text, "手术", base_time)

                surgery_event = self._create_event(
                    event_type=EventType.PROCEDURE,
                    timestamp=surgery_time or datetime.now(),
                    description=f"手术/操作：{surgery_name}",
                    content=surgery_name,
                    source=EventSource.EMR,
                    tags=["手术"],
                )
                events.append(surgery_event)

        # 麻醉方式
        anesthesia_pattern = r"麻醉[方式：:]\s*([\u4e00-\u9fa5]+)"
        anesthesia_match = re.search(anesthesia_pattern, text)
        if anesthesia_match:
            anesthesia_event = self._create_event(
                event_type=EventType.PROCEDURE,
                timestamp=base_time or datetime.now(),
                description=f"麻醉方式：{anesthesia_match.group(1)}",
                content=anesthesia_match.group(1),
                source=EventSource.EMR,
                tags=["麻醉"],
            )
            events.append(anesthesia_event)

        return events


class NursingRecordParser(ClinicalEventParser):
    """护理记录解析器"""

    def parse(self, text: str, base_time: Optional[datetime] = None) -> list[ClinicalEvent]:
        """从文本中提取护理记录事件"""
        events = []

        # 护理记录条目
        nursing_record_pattern = r"\d{4}[-/]\d{2}[-/]\d{2}\s*\d{2}:\d{2}[^\n]*"
        matches = re.findall(nursing_record_pattern, text)

        for match in matches:
            time_match = re.match(r"(\d{4}[-/]\d{2}[-/]\d{2}\s*\d{2}:\d{2})", match)
            if time_match:
                record_time = self._parse_datetime(time_match.group(1), base_time)
                content = re.sub(r"^\d{4}[-/]\d{2}[-/]\d{2}\s*\d{2}:\d{2}\s*", "", match)

                nursing_event = self._create_event(
                    event_type=EventType.NURSING,
                    timestamp=record_time or datetime.now(),
                    description=f"护理记录：{content[:50]}...",
                    content=content,
                    source=EventSource.NURSING,
                    tags=["护理记录"],
                )
                events.append(nursing_event)

        return events


def parse_medical_record(text: str, base_time: Optional[datetime] = None) -> MedicalRecord:
    """
    解析病历文本的入口函数（带缓存）

    Args:
        text: 原始病历文本
        base_time: 基准时间（用于相对时间解析）

    Returns:
        MedicalRecord: 解析后的病历对象
    """
    if not text or not text.strip():
        # 返回空病历
        return MedicalRecord(
            patient_id="UNKNOWN",
            admission_time=datetime.now(),
            discharge_time=datetime.now(),
            diagnosis="",
            original_text=text,
        )

    # 使用缓存的基础解析结果
    text_hash = _compute_text_hash(text)
    cached_basic = _cached_basic_parse(text_hash, text)

    # 确定基准时间
    if base_time is None:
        # 优先使用缓存中的入院时间（如果解析成功）
        cached_admission = cached_basic.get("admission_time")
        if cached_admission is not None and cached_admission is not _PARSE_FAILED:
            base_time = cached_admission
        else:
            base_time = datetime.now()

    all_events: list[ClinicalEvent] = []

    # 使用各个解析器解析文本
    parsers = [
        AdmissionRecordParser(),
        DiagnosisParser(),
        LabResultParser(),
        OrderParser(),
        DischargeSummaryParser(),
        VitalSignsParser(),
        ProcedureParser(),
        NursingRecordParser(),
    ]

    for parser in parsers:
        try:
            events = parser.parse(text, base_time)
            all_events.extend(events)
        except Exception:
            # 单个解析器失败不影响整体，继续解析
            continue

    # 按时间排序
    all_events.sort(key=lambda e: e.timestamp)

    # 使用缓存中的值（对于时间，要检查是否解析成功）
    patient_id = cached_basic.get("patient_id", "UNKNOWN")

    cached_admission = cached_basic.get("admission_time")
    admission_time = cached_admission if cached_admission is not None and cached_admission is not _PARSE_FAILED else base_time

    cached_discharge = cached_basic.get("discharge_time")
    discharge_time = cached_discharge if cached_discharge is not None and cached_discharge is not _PARSE_FAILED else base_time

    diagnosis = cached_basic.get("diagnosis", "")
    department = cached_basic.get("department")
    discharge_outcome = cached_basic.get("discharge_outcome", "")

    # 构建MedicalRecord
    record = MedicalRecord(
        patient_id=patient_id,
        admission_time=admission_time,
        discharge_time=discharge_time,
        diagnosis=diagnosis,
        events=all_events,
        original_text=text,
        department=department,
        discharge_outcome=discharge_outcome,
    )

    return record


def parse_medical_record_with_llm(text: str, api_key: Optional[str] = None) -> MedicalRecord:
    """
    使用LLM辅助解析病历文本（当正则解析不充分时）

    Args:
        text: 原始病历文本
        api_key: OpenAI API密钥

    Returns:
        MedicalRecord: 解析后的病历对象
    """
    # 先用正则解析
    record = parse_medical_record(text)

    # 如果LLM可用，进一步处理
    if api_key:
        # 这里可以添加LLM辅助解析逻辑
        # 目前先返回正则解析结果
        pass

    return record
