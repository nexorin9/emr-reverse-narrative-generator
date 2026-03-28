"""
置信度评分系统
实现遗漏线索的置信度评分算法
"""

import re
from typing import Optional, Literal

from .models import (
    OmissionDetail,
    Timeline,
    ClinicalEvent,
    EventType,
    ConfidenceLevel,
)


class ConfidenceScorer:
    """
    置信度评分器

    从多个维度评估遗漏线索的置信度：
    - 证据强度：逆向叙事中提供的证据质量
    - 时间线一致性：遗漏线索与时间线的吻合程度
    - LLM一致性：逆向叙事文本内部的一致性
    """

    # 临床关键词及其权重
    CLINICAL_KEYWORDS = {
        "用药": 0.15,
        "药物": 0.15,
        "剂量": 0.2,
        "途径": 0.1,
        "检验": 0.15,
        "结果": 0.1,
        "阳性": 0.15,
        "阴性": 0.15,
        "症状": 0.12,
        "体征": 0.12,
        "主诉": 0.1,
        "诊断": 0.15,
        "治疗": 0.12,
        "手术": 0.18,
        "检查": 0.1,
        "监测": 0.15,
        "记录": 0.05,
    }

    # 时间相关词汇
    TIME_KEYWORDS = [
        "小时前", "天前", "周前", "月前",
        "持续", "反复", "再发", "加重", "减轻",
        "突发", "渐起", "入院时", "出院时",
        "入院", "出院", "第", "日后",
    ]

    def __init__(self):
        """初始化置信度评分器"""
        pass

    def score_omission(
        self,
        omission: OmissionDetail,
        reverse_evidence: Optional[list[str]] = None,
        timeline: Optional[Timeline] = None,
        reverse_text: Optional[str] = None,
    ) -> float:
        """
        评估遗漏线索的置信度

        Args:
            omission: 遗漏线索
            reverse_evidence: 逆向叙事提供的证据列表
            timeline: 时间线
            reverse_text: 逆向叙事全文

        Returns:
            置信度分数 0-1
        """
        # 证据强度评分
        evidence_score = self._score_by_evidence_strength(
            omission.description, reverse_evidence or []
        )

        # 时间线一致性评分
        timeline_score = self._score_by_timeline_consistency(
            omission.description, timeline
        )

        # LLM一致性评分
        llm_score = self._score_by_llm_consistency(reverse_text or "")

        # 综合评分：加权平均
        overall = (
            evidence_score * 0.4 +
            timeline_score * 0.3 +
            llm_score * 0.3
        )

        return min(max(overall, 0.0), 1.0)

    def _score_by_evidence_strength(
        self, claim: str, reverse_evidence: list[str]
    ) -> float:
        """
        基于证据强度评分

        Args:
            claim: 遗漏的临床主张
            reverse_evidence: 逆向叙事提供的证据列表

        Returns:
            置信度分数 0-1
        """
        if not reverse_evidence:
            # 无证据时使用基础分数
            return self._score_by_clinical_relevance(claim)

        score = 0.5  # 基础分数

        # 证据数量加成
        evidence_count = len(reverse_evidence)
        if evidence_count >= 3:
            score += 0.15
        elif evidence_count >= 2:
            score += 0.1
        elif evidence_count >= 1:
            score += 0.05

        # 证据与主张的相关性
        claim_keywords = self._extract_keywords(claim)
        relevant_count = 0

        for evidence in reverse_evidence:
            evidence_keywords = self._extract_keywords(evidence)
            overlap = claim_keywords & evidence_keywords
            if overlap:
                relevant_count += 1

        if evidence_count > 0:
            relevance_ratio = relevant_count / evidence_count
            score += relevance_ratio * 0.2

        # 临床相关性加成
        score += self._score_by_clinical_relevance(claim) * 0.15

        return min(max(score, 0.0), 1.0)

    def _score_by_clinical_relevance(self, claim: str) -> float:
        """
        评估临床相关性

        Args:
            claim: 临床主张

        Returns:
            临床相关性分数 0-1
        """
        score = 0.0

        for keyword, weight in self.CLINICAL_KEYWORDS.items():
            if keyword in claim:
                score += weight
                break

        # 默认基础分数
        if score == 0:
            score = 0.3

        return min(score, 1.0)

    def _score_by_timeline_consistency(
        self, claim: str, timeline: Optional[Timeline]
    ) -> float:
        """
        基于时间线一致性评分

        Args:
            claim: 临床主张
            timeline: 时间线

        Returns:
            置信度分数 0-1
        """
        if not timeline or not timeline.events:
            return 0.5  # 无时间线时返回中等分数

        score = 0.5  # 基础分数

        # 检查是否有时间相关信息
        has_time_info = any(tk in claim for tk in self.TIME_KEYWORDS)
        if has_time_info:
            score += 0.15

        # 检查时间线中是否有相关事件类型
        claim_type = self._infer_event_type(claim)
        if claim_type:
            related_events = [
                e for e in timeline.events
                if e.event_type == claim_type
            ]
            if related_events:
                score += 0.2

                # 检查时间顺序是否一致
                if self._check_temporal_consistency(claim, related_events):
                    score += 0.1

        # 时间线完整性加成
        event_count = len(timeline.events)
        if event_count >= 10:
            score += 0.1
        elif event_count >= 5:
            score += 0.05

        return min(max(score, 0.0), 1.0)

    def _infer_event_type(self, claim: str) -> Optional[EventType]:
        """
        从主张中推断事件类型

        Args:
            claim: 临床主张

        Returns:
            推断的事件类型，若无法推断则返回None
        """
        claim_lower = claim.lower()

        # 用药相关
        if any(kw in claim for kw in ["药", "用药", "口服", "静脉", "皮下", "肌注"]):
            return EventType.MEDICATION

        # 检验相关
        if any(kw in claim for kw in ["检验", "检查", "查", "结果", "阳性", "阴性"]):
            return EventType.LAB_RESULT

        # 诊断相关
        if any(kw in claim for kw in ["诊断", "考虑", "疑似"]):
            return EventType.DIAGNOSIS

        # 手术/操作相关
        if any(kw in claim for kw in ["手术", "操作", "行", "做"]):
            return EventType.PROCEDURE

        # 生命体征相关
        if any(kw in claim for kw in ["血压", "体温", "心率", "呼吸", "血氧"]):
            return EventType.VITAL_SIGNS

        # 护理相关
        if any(kw in claim for kw in ["护理", "记录", "观察"]):
            return EventType.NURSING

        return None

    def _check_temporal_consistency(
        self, claim: str, related_events: list[ClinicalEvent]
    ) -> bool:
        """
        检查时间一致性

        Args:
            claim: 临床主张
            related_events: 相关事件列表

        Returns:
            是否时间一致
        """
        if not related_events:
            return False

        # 提取主张中的时间表达
        claim_time = self._extract_time_expression(claim)

        if not claim_time:
            return True  # 无时间表达时默认为一致

        # 检查事件时间是否符合主张
        event_times = [e.timestamp for e in related_events]

        # 简单检查：如果有时间信息，返回True
        # 实际实现可以更复杂地比对时间
        return len(event_times) > 0

    def _extract_time_expression(self, text: str) -> Optional[str]:
        """
        提取时间表达

        Args:
            text: 输入文本

        Returns:
            时间表达字符串，若无则返回None
        """
        time_patterns = [
            r"(\d+)\s*(?:小时|天|周|月)前",
            r"第(\d+)\s*(?:天|日)",
            r"持续(\d+)\s*(?:小时|天)",
            r"(入院|出院)时",
        ]

        for pattern in time_patterns:
            match = re.search(pattern, text)
            if match:
                return match.group(0)

        return None

    def _score_by_llm_consistency(self, reverse_text: str) -> float:
        """
        基于LLM一致性评分

        分析逆向叙事文本的内部一致性

        Args:
            reverse_text: 逆向叙事全文

        Returns:
            置信度分数 0-1
        """
        if not reverse_text:
            return 0.5  # 无文本时返回中等分数

        score = 0.5  # 基础分数

        # 文本长度合理性
        length = len(reverse_text)
        if 100 <= length <= 2000:
            score += 0.15
        elif length < 50:
            score -= 0.15

        # 内部一致性检查：关键元素是否存在
        required_elements = [
            "因为", "所以", "导致",  # 因果逻辑
            "患者", "入院",  # 基本信息
        ]

        present_count = sum(1 for elem in required_elements if elem in reverse_text)
        consistency_ratio = present_count / len(required_elements)

        score += consistency_ratio * 0.2

        # 否定/不确定性检查
        uncertainty_markers = ["可能", "疑似", "不确定", "未明确"]
        certainty_markers = ["明确", "确定", "诊断为", "确诊"]

        uncertainty_count = sum(1 for m in uncertainty_markers if m in reverse_text)
        certainty_count = sum(1 for m in certainty_markers if m in reverse_text)

        if certainty_count > uncertainty_count:
            score += 0.1
        elif uncertainty_count > certainty_count * 2:
            score -= 0.1

        # 重复检查
        lines = reverse_text.split("\n")
        unique_lines = len(set(lines))
        total_lines = len(lines)

        if total_lines > 0:
            repetition_ratio = unique_lines / total_lines
            if repetition_ratio < 0.3:
                score -= 0.1  # 过度重复降低分数

        return min(max(score, 0.0), 1.0)

    def get_overall_confidence(
        self,
        omission: OmissionDetail,
        reverse_evidence: Optional[list[str]] = None,
        timeline: Optional[Timeline] = None,
        reverse_text: Optional[str] = None,
    ) -> float:
        """
        获取综合置信度

        Args:
            omission: 遗漏线索
            reverse_evidence: 逆向叙事证据列表
            timeline: 时间线
            reverse_text: 逆向叙事全文

        Returns:
            综合置信度分数 0-1
        """
        # 如果遗漏已有置信度，将其纳入考虑
        base_score = omission.confidence if omission.confidence > 0 else 0.5

        # 计算新的置信度
        calculated_score = self.score_omission(
            omission, reverse_evidence, timeline, reverse_text
        )

        # 综合：基础分数和计算分数的加权平均
        overall = base_score * 0.3 + calculated_score * 0.7

        return min(max(overall, 0.0), 1.0)

    def get_confidence_level(self, confidence: float) -> ConfidenceLevel:
        """
        将数值置信度转换为等级

        Args:
            confidence: 置信度数值 0-1

        Returns:
            置信度等级
        """
        if confidence >= 0.8:
            return ConfidenceLevel.HIGH
        elif confidence >= 0.5:
            return ConfidenceLevel.MEDIUM
        else:
            return ConfidenceLevel.LOW

    def score_batch(
        self,
        omissions: list[OmissionDetail],
        timeline: Optional[Timeline] = None,
        reverse_text: Optional[str] = None,
    ) -> list[OmissionDetail]:
        """
        批量评分遗漏线索

        Args:
            omissions: 遗漏线索列表
            timeline: 时间线
            reverse_text: 逆向叙事全文

        Returns:
            更新后的遗漏线索列表
        """
        for omission in omissions:
            new_confidence = self.score_omission(
                omission, [], timeline, reverse_text
            )
            omission.confidence = new_confidence

        return omissions

    def get_confidence_color(self, confidence: float) -> str:
        """
        获取置信度对应的颜色

        Args:
            confidence: 置信度数值 0-1

        Returns:
            颜色代码
        """
        if confidence >= 0.7:
            return "#dc2626"  # 红色 - 高
        elif confidence >= 0.4:
            return "#f59e0b"  # 黄色 - 中
        else:
            return "#22c55e"  # 绿色 - 低

    def _extract_keywords(self, text: str) -> set[str]:
        """
        从文本中提取关键词

        Args:
            text: 输入文本

        Returns:
            关键词集合
        """
        # 移除标记和标点
        text = re.sub(r"\[[^\]]+\]", "", text)  # 移除 [category] 标记
        text = re.sub(r"[^\w\u4e00-\u9fff]", " ", text)  # 保留中文和字母数字

        # 分词
        words = set(text.split())

        # 过滤太短的词
        words = {w for w in words if len(w) >= 2}

        return words


# 便捷函数
def create_confidence_scorer() -> ConfidenceScorer:
    """创建置信度评分器实例"""
    return ConfidenceScorer()


def score_omission(
    omission: OmissionDetail,
    reverse_evidence: Optional[list[str]] = None,
    timeline: Optional[Timeline] = None,
    reverse_text: Optional[str] = None,
) -> float:
    """
    快速评分遗漏线索

    Args:
        omission: 遗漏线索
        reverse_evidence: 逆向叙事证据列表
        timeline: 时间线
        reverse_text: 逆向叙事全文

    Returns:
        置信度分数 0-1
    """
    scorer = ConfidenceScorer()
    return scorer.score_omission(omission, reverse_evidence, timeline, reverse_text)