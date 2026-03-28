"""
差异分析引擎
对比正向叙事与逆向叙事，识别遗漏线索
"""

import re
from typing import Optional

from .models import (
    DiffResult,
    OmissionDetail,
    ReverseNarrative,
    Timeline,
    ClinicalEvent,
    EventType,
)


class DiffEngine:
    """
    差异分析引擎

    对比原始病历（正向叙事）与逆向生成的叙事，
    识别可能遗漏的临床线索。
    """

    # 临床关键词模式
    CLINICAL_PATTERNS = {
        "用药": [
            r"使用?了?(.+?)(?:药物?|药)",
            r"给予?(.+?)(?:药物?|药)",
            r"口服(.+?)",
            r"静脉(.+?)",
            r"皮下(.+?)",
            r"肌注(.+?)",
        ],
        "检验": [
            r"(.+?)结果?异常",
            r"(.+?)阳性",
            r"(.+?)阴性",
            r"(.+?)升高",
            r"(.+?)降低",
            r"查(.+?)",
        ],
        "症状": [
            r"(?:出现?|发生?)(.+?)症状",
            r"(?:伴随?|合并?)(.+?)",
            r"主诉(.+?)",
        ],
        "诊断": [
            r"诊断(?:为|是)(.+?)",
            r"考虑(.+?)",
            r"疑似(.+?)",
            r"排除(.+?)",
        ],
        "操作": [
            r"(?:行|做|进行)(.+?)(?:手术|操作|检查)",
            r"(?:手术|操作)(.+?)",
        ],
    }

    # 时间相关词汇
    TIME_PATTERNS = [
        r"(\d+)(?:小时|小时|天|周|月)前",
        r"持续(\d+)(?:小时|天|周)",
        r"反复(.+?)",
        r"再发(.+?)",
    ]

    def __init__(self, use_mock: bool = False):
        """
        初始化差异分析引擎

        Args:
            use_mock: 是否使用模拟模式（无LLM API时）
        """
        self.use_mock = use_mock

    def analyze(
        self,
        original_text: str,
        reverse_narrative: ReverseNarrative,
        timeline: Optional[Timeline] = None,
    ) -> DiffResult:
        """
        分析原始文本与逆向叙事的差异

        Args:
            original_text: 原始病历文本（正向叙事）
            reverse_narrative: 逆向生成的叙事
            timeline: 时间线（可选）

        Returns:
            DiffResult: 差异分析结果
        """
        # 提取关键临床主张
        forward_claims = self._extract_key_claims(original_text)
        reverse_claims = self._extract_key_claims(reverse_narrative.generated_text)

        # 对比主张，找出遗漏
        comparison_results = self._compare_claims(forward_claims, reverse_claims)

        # 生成遗漏线索列表
        omissions = []
        context = self._build_context(original_text, timeline)

        for claim, is_omitted, match_score in comparison_results:
            if is_omitted:
                confidence = self._score_omission_likelihood(claim, context)
                category = self._categorize_claim(claim)
                location = self._find_claim_location(claim, original_text)

                omission = OmissionDetail(
                    description=f"逆向叙事提及但原始病历未明确记录：{claim}",
                    location=location,
                    line_number=self._find_line_number(claim, original_text),
                    confidence=confidence,
                    category=category,
                )
                omissions.append(omission)

        # 计算整体置信度
        overall_confidence = self._calculate_overall_confidence(
            omissions, reverse_narrative.confidence
        )

        return DiffResult(
            omissions=omissions,
            forward_narrative=original_text,
            reverse_narrative=reverse_narrative.generated_text,
            overall_confidence=overall_confidence,
        )

    def _extract_key_claims(self, text: str) -> list[str]:
        """
        从文本中提取关键临床主张

        Args:
            text: 输入文本

        Returns:
            提取的关键主张列表
        """
        if not text:
            return []

        claims = []
        lines = text.split("\n")

        for line in lines:
            line = line.strip()
            if not line:
                continue

            # 提取时间信息
            time_info = self._extract_time_info(line)
            if time_info:
                claims.append(time_info)

            # 提取临床关键词相关主张
            for category, patterns in self.CLINICAL_PATTERNS.items():
                for pattern in patterns:
                    matches = re.findall(pattern, line)
                    for match in matches:
                        if isinstance(match, tuple):
                            match = match[0] if match[0] else match[1] if len(match) > 1 else ""
                        if match and len(match) > 1:
                            claims.append(f"[{category}]{match.strip()}")

            # 提取诊断相关
            diagnosis_match = re.search(r"([^,，。.\n]+?(?:诊断|考虑|疑似)[^,，。.\n]+)", line)
            if diagnosis_match:
                claims.append(diagnosis_match.group(1).strip())

        # 去重但保持顺序
        seen = set()
        unique_claims = []
        for claim in claims:
            claim_key = claim[:50]  # 基于前50字符去重
            if claim_key not in seen:
                seen.add(claim_key)
                unique_claims.append(claim)

        return unique_claims

    def _extract_time_info(self, line: str) -> Optional[str]:
        """从行中提取时间相关信息"""
        # 检查是否包含时间相关表达
        time_keywords = [
            "小时前", "天前", "周前", "月前",
            "持续", "反复", "再发", "加重", "减轻",
            "突发", "渐起", "入院", "出院",
        ]

        for keyword in time_keywords:
            if keyword in line:
                # 提取包含时间的完整短语
                match = re.search(
                    rf"([^,，。.\n]*{keyword}[^,，。.\n]*)",
                    line
                )
                if match:
                    return match.group(1).strip()

        return None

    def _compare_claims(
        self, forward_claims: list[str], reverse_claims: list[str]
    ) -> list[tuple[str, bool, float]]:
        """
        对比正向叙事与逆向叙事的主张

        Args:
            forward_claims: 正向叙事主张列表
            reverse_claims: 逆向叙事主张列表

        Returns:
            [(主张, 是否遗漏, 匹配分数)] 列表
        """
        results = []

        for reverse_claim in reverse_claims:
            # 在正向主张中查找匹配
            match_score = self._find_best_match(reverse_claim, forward_claims)

            # 如果匹配分数低于阈值，认为是遗漏
            is_omitted = match_score < 0.6

            results.append((reverse_claim, is_omitted, match_score))

        return results

    def _find_best_match(self, claim: str, claim_list: list[str]) -> float:
        """
        在主张列表中查找最佳匹配

        使用简单的词汇重叠计算匹配分数

        Args:
            claim: 要匹配的claim
            claim_list: 被搜索的claim列表

        Returns:
            匹配分数 0-1
        """
        if not claim_list:
            return 0.0

        # 提取claim中的关键词
        claim_keywords = self._extract_keywords(claim)

        best_score = 0.0

        for target_claim in claim_list:
            target_keywords = self._extract_keywords(target_claim)

            if not target_keywords:
                continue

            # 计算重叠
            overlap = len(claim_keywords & target_keywords)
            max_len = max(len(claim_keywords), len(target_keywords))

            if max_len > 0:
                score = overlap / max_len
                best_score = max(best_score, score)

        return best_score

    def _extract_keywords(self, text: str) -> set[str]:
        """从文本中提取关键词"""
        # 移除标记和标点
        text = re.sub(r"\[[^\]]+\]", "", text)  # 移除 [category] 标记
        text = re.sub(r"[^\w\u4e00-\u9fff]", " ", text)  # 保留中文和字母数字

        # 分词（简单按字符）
        words = set(text.split())

        # 过滤太短的词
        words = {w for w in words if len(w) >= 2}

        return words

    def _score_omission_likelihood(
        self, claim: str, context: dict
    ) -> float:
        """
        评估遗漏可能性分数

        Args:
            claim: 遗漏的临床主张
            context: 上下文信息

        Returns:
            置信度分数 0-1
        """
        score = 0.5  # 基础分数

        # 临床相关性调整
        clinical_keywords = [
            "用药", "药物", "剂量", "途径",
            "检验", "结果", "阳性", "阴性",
            "症状", "体征", "主诉",
            "诊断", "治疗", "手术",
        ]

        claim_lower = claim.lower()
        for keyword in clinical_keywords:
            if keyword in claim:
                score += 0.1
                break

        # 时间线一致性调整
        if context.get("timeline"):
            timeline_events = context["timeline"]
            if any(e.event_type == EventType.MEDICATION for e in timeline_events):
                if "[用药]" in claim or "药" in claim:
                    score += 0.15

        # 逆向叙事置信度调整
        if context.get("reverse_confidence"):
            score = score * 0.5 + context["reverse_confidence"] * 0.5

        # 限制在0-1范围
        return min(max(score, 0.0), 1.0)

    def _categorize_claim(self, claim: str) -> str:
        """对遗漏线索进行分类"""
        for category, patterns in self.CLINICAL_PATTERNS.items():
            for pattern in patterns:
                if re.search(pattern, claim):
                    return category

        # 默认分类
        if any(kw in claim for kw in ["诊断", "考虑", "疑似"]):
            return "诊断"
        elif any(kw in claim for kw in ["时间", "持续", "反复"]):
            return "时间线"
        else:
            return "general"

    def _find_claim_location(self, claim: str, original_text: str) -> str:
        """在原始文本中查找主张的位置"""
        # 简化实现：返回"未找到"
        # 实际实现可以返回更精确的位置信息
        return "未在原始病历中明确记录"

    def _find_line_number(self, claim: str, original_text: str) -> Optional[int]:
        """查找主张在原始文本中的行号"""
        lines = original_text.split("\n")
        claim_keywords = self._extract_keywords(claim)

        if not claim_keywords:
            return None

        for i, line in enumerate(lines, 1):
            line_keywords = self._extract_keywords(line)
            if claim_keywords & line_keywords:
                return i

        return None

    def _build_context(
        self, original_text: str, timeline: Optional[Timeline]
    ) -> dict:
        """构建分析上下文"""
        context = {
            "original_text": original_text,
            "timeline": timeline.events if timeline else [],
        }
        return context

    def _calculate_overall_confidence(
        self, omissions: list[OmissionDetail], reverse_confidence: float
    ) -> float:
        """计算整体置信度"""
        if not omissions:
            return 1.0  # 无遗漏时置信度最高

        # 基于遗漏数量和置信度计算
        avg_omission_confidence = sum(o.confidence for o in omissions) / len(omissions)

        # 遗漏越多，置信度越低
        omission_penalty = min(len(omissions) * 0.05, 0.3)

        overall = reverse_confidence * 0.6 + avg_omission_confidence * 0.4 - omission_penalty

        return min(max(overall, 0.0), 1.0)

    def generate_diff_report(self, diff_result: DiffResult) -> str:
        """
        生成差异分析报告文本

        Args:
            diff_result: 差异分析结果

        Returns:
            格式化的报告文本
        """
        lines = []
        lines.append("=" * 60)
        lines.append("病历差异分析报告")
        lines.append("=" * 60)
        lines.append("")

        # 遗漏线索统计
        high_conf = diff_result.get_high_confidence_omissions(0.7)
        medium_conf = [
            o for o in diff_result.omissions
            if 0.4 <= o.confidence < 0.7
        ]
        low_conf = [
            o for o in diff_result.omissions
            if o.confidence < 0.4
        ]

        lines.append(f"【遗漏线索统计】")
        lines.append(f"  高置信度遗漏: {len(high_conf)} 条")
        lines.append(f"  中置信度遗漏: {len(medium_conf)} 条")
        lines.append(f"  低置信度遗漏: {len(low_conf)} 条")
        lines.append(f"  整体置信度: {diff_result.overall_confidence:.2f}")
        lines.append("")

        # 高置信度遗漏详情
        if high_conf:
            lines.append("【高置信度遗漏线索】")
            for i, omission in enumerate(high_conf, 1):
                lines.append(f"  {i}. {omission.description}")
                lines.append(f"     类别: {omission.category}")
                lines.append(f"     置信度: {omission.confidence:.2f}")
                if omission.location:
                    lines.append(f"     位置: {omission.location}")
                lines.append("")
            lines.append("")

        # 中置信度遗漏详情
        if medium_conf:
            lines.append("【中置信度遗漏线索】")
            for i, omission in enumerate(medium_conf, 1):
                lines.append(f"  {i}. {omission.description}")
                lines.append(f"     类别: {omission.category}")
                lines.append(f"     置信度: {omission.confidence:.2f}")
                lines.append("")
            lines.append("")

        # 低置信度遗漏详情
        if low_conf:
            lines.append("【低置信度遗漏线索】(可能需人工复核)")
            for i, omission in enumerate(low_conf, 1):
                lines.append(f"  {i}. {omission.description}")
                lines.append(f"     置信度: {omission.confidence:.2f}")
                lines.append("")

        # 叙事对比摘要
        lines.append("")
        lines.append("【叙事对比】")
        lines.append(f"  正向叙事长度: {len(diff_result.forward_narrative)} 字符")
        lines.append(f"  逆向叙事长度: {len(diff_result.reverse_narrative)} 字符")

        lines.append("")
        lines.append("=" * 60)

        return "\n".join(lines)
