"""
LLM逆向叙事生成器
从出院病历的结局倒推重写完整叙事
"""

import os
import json
import re
import time
from datetime import datetime
from typing import Optional
from functools import wraps

from .models import (
    Timeline,
    ReverseNarrative,
    ClinicalEvent,
)


# ============== Retry Decorator ==============


def with_retry(max_retries: int = 3, delay: float = 1.0, backoff: float = 2.0):
    """
    重试装饰器

    Args:
        max_retries: 最大重试次数
        delay: 初始延迟时间（秒）
        backoff: 退避系数
    """
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            last_exception = None
            for attempt in range(max_retries + 1):
                try:
                    return func(*args, **kwargs)
                except Exception as e:
                    last_exception = e
                    if attempt < max_retries:
                        wait_time = delay * (backoff ** attempt)
                        import warnings
                        warnings.warn(
                            f"调用失败（第{attempt + 1}/{max_retries + 1}次）: {e}，"
                            f"{wait_time:.1f}秒后重试...",
                            UserWarning,
                            stacklevel=2
                        )
                        time.sleep(wait_time)
                    else:
                        import warnings
                        warnings.warn(
                            f"调用失败（已重试{max_retries}次）: {e}",
                            UserWarning,
                            stacklevel=2
                        )
            raise last_exception
        return wrapper
    return decorator


# 默认Prompt模板
DEFAULT_REVERSE_NARRATIVE_TEMPLATE = """你是一位资深临床医生，擅长从结果倒推诊疗过程。请根据以下出院结局和诊断，从时间线中提取关键线索，重写一个符合医学逻辑的逆向叙事。

## 诊断
{diagnosis}

## 出院结局
{outcome}

## 临床事件时间线
{timeline_text}

## 任务要求
1. 从结局倒推，识别导致该结局的关键诊疗节点
2. 识别时间线中可能被遗漏的线索或异常信号
3. 识别临床决策的关键分叉点
4. 用叙述性文字重写整个诊疗过程，突出关键发现和决策

## 输出格式（JSON）
{{
    "narrative": "逆向叙事文本（300-800字）",
    "basis": ["依据1", "依据2", ...],
    "evidence_items": ["关键证据1", "关键证据2", ...],
    "confidence": 0.0-1.0之间的置信度评分,
    "omission_hypotheses": ["可能的遗漏线索1", ...]
}}

请直接输出JSON，不要有其他内容。
"""


class ReverseNarrativeGenerator:
    """
    逆向叙事生成器

    从出院病历的结局倒推，生成符合医学逻辑的逆向叙事，
    识别原始正向叙事中可能遗漏的线索。
    """

    def __init__(
        self,
        api_key: Optional[str] = None,
        model_name: str = "gpt-4",
        temperature: float = 0.7,
        base_url: Optional[str] = None,
    ):
        """
        初始化逆向叙事生成器

        Args:
            api_key: OpenAI API密钥（可从环境变量OPENAI_API_KEY读取）
            model_name: 使用的模型名称
            temperature: 生成温度参数
            base_url: API基础URL（支持自定义代理或Azure OpenAI等）
        """
        self.api_key = api_key or os.getenv("OPENAI_API_KEY", "")
        self.model_name = model_name
        self.temperature = temperature
        self.base_url = base_url or os.getenv("OPENAI_BASE_URL")

        if not self.api_key:
            import warnings
            warnings.warn(
                "OPENAI_API_KEY未设置，将使用模拟模式（mock mode）。"
                "实际调用不会发生，仅返回结构化的模拟数据。",
                UserWarning,
                stacklevel=2
            )
            self._mock_mode = True
        else:
            self._mock_mode = False

    def _build_reverse_prompt(
        self,
        outcome: str,
        diagnosis: str,
        timeline: Timeline
    ) -> str:
        """
        构建逆向叙事Prompt

        Args:
            outcome: 出院结局
            diagnosis: 主要诊断
            timeline: 临床事件时间线

        Returns:
            格式化后的Prompt字符串
        """
        # 将时间线转换为文本描述
        timeline_text = self._format_timeline(timeline)

        # 使用默认模板
        prompt = DEFAULT_REVERSE_NARRATIVE_TEMPLATE.format(
            diagnosis=diagnosis,
            outcome=outcome,
            timeline_text=timeline_text,
        )

        return prompt

    def _format_timeline(self, timeline: Timeline) -> str:
        """
        将时间线格式化为文本描述

        Args:
            timeline: Timeline对象

        Returns:
            时间线文本描述
        """
        events = timeline.get_event_sequence()
        if not events:
            return "（时间线为空）"

        lines = []
        for i, event in enumerate(events, 1):
            time_str = event.timestamp.strftime("%Y-%m-%d %H:%M")
            event_type = event.event_type.value
            desc = event.description

            # 简化描述长度
            if len(desc) > 100:
                desc = desc[:100] + "..."

            lines.append(f"{i}. [{time_str}] {event_type}: {desc}")

            # 如果有详细内容，添加缩进的额外信息
            if event.content and event.content != desc:
                content = event.content[:100] + "..." if len(event.content) > 100 else event.content
                lines.append(f"   详情: {content}")

        return "\n".join(lines)

    def generate(
        self,
        diagnosis: str,
        outcome: str,
        timeline: Timeline,
    ) -> ReverseNarrative:
        """
        生成逆向叙事

        Args:
            diagnosis: 主要诊断
            outcome: 出院结局
            timeline: 临床事件时间线

        Returns:
            ReverseNarrative对象
        """
        prompt = self._build_reverse_prompt(outcome, diagnosis, timeline)
        response = self._call_llm(prompt)
        reverse_narrative = self._parse_llm_response(response)

        # 更新模型信息
        reverse_narrative.model_used = self.model_name

        return reverse_narrative

    def _call_llm(self, prompt: str) -> str:
        """
        调用LLM API

        Args:
            prompt: 格式化后的Prompt

        Returns:
            LLM响应文本
        """
        if self._mock_mode:
            return self._generate_mock_response()

        return self._call_llm_with_retry(prompt)

    @with_retry(max_retries=3, delay=1.0, backoff=2.0)
    def _call_llm_with_retry(self, prompt: str) -> str:
        """
        调用LLM API（带重试）

        Args:
            prompt: 格式化后的Prompt

        Returns:
            LLM响应文本
        """
        import openai

        # 配置API
        if self.base_url:
            client = openai.OpenAI(
                api_key=self.api_key,
                base_url=self.base_url,
            )
        else:
            client = openai.OpenAI(api_key=self.api_key)

        # 调用API
        response = client.chat.completions.create(
            model=self.model_name,
            messages=[
                {
                    "role": "system",
                    "content": "你是一位资深临床医生，擅长从结果倒推诊疗过程，输出严格JSON格式。"
                },
                {
                    "role": "user",
                    "content": prompt
                }
            ],
            temperature=self.temperature,
            max_tokens=2000,
        )

        return response.choices[0].message.content

    def _generate_mock_response(self) -> str:
        """
        生成模拟响应（用于测试或API不可用时）

        Returns:
            模拟的JSON响应
        """
        mock_response = {
            "narrative": "患者因'反复腹胀伴乏力1月余'入院。入院后完善检查发现肝功能异常，ALT/AST升高，白蛋白偏低。追问病史发现患者有长期饮酒史（约10年，每日约100g酒精）。腹部CT提示脂肪肝、脾大。综合考虑酒精性肝病诊断明确。住院期间给予保肝药物治疗，并进行戒酒宣教。经治疗后患者症状好转，肝功能指标有所改善后出院。",
            "basis": [
                "结局为'好转'，提示治疗有效",
                "肝功能异常提示存在肝脏损伤",
                "白蛋白偏低提示肝脏合成功能下降",
                "CT发现脂肪肝和脾大符合酒精性肝病表现",
                "长期饮酒史是酒精性肝病的重要病因"
            ],
            "evidence_items": [
                "ALT 85 U/L, AST 120 U/L（提示肝细胞损伤）",
                "白蛋白 32 g/L（低于正常下限）",
                "腹部CT：脂肪肝、脾大",
                "饮酒史：10年，每日约100g酒精"
            ],
            "confidence": 0.85,
            "omission_hypotheses": [
                "入院时是否进行了肝炎病毒筛查？",
                "患者是否有服用肝损药物史？",
                "是否进行了肝纤维化评估（如FibroScan）？"
            ]
        }

        return json.dumps(mock_response, ensure_ascii=False)

    def _parse_llm_response(self, response: str) -> ReverseNarrative:
        """
        解析LLM响应

        Args:
            response: LLM返回的原始文本

        Returns:
            ReverseNarrative对象
        """
        try:
            # 尝试提取JSON
            json_str = self._extract_json(response)

            if json_str:
                data = json.loads(json_str)
            else:
                # 如果无法解析JSON，使用默认结构
                data = self._parse_fallback(response)

            # 提取各字段
            narrative_text = data.get("narrative", "")
            basis = data.get("basis", [])
            evidence_items = data.get("evidence_items", [])
            confidence = float(data.get("confidence", 0.5))
            omission_hypotheses = data.get("omission_hypotheses", [])

            # 合并依据
            all_basis = list(basis) + list(omission_hypotheses)

            return ReverseNarrative(
                generated_text=narrative_text,
                basis=all_basis,
                confidence=confidence,
                evidence_items=evidence_items,
                generated_at=datetime.now(),
            )

        except json.JSONDecodeError as e:
            import warnings
            warnings.warn(
                f"JSON解析失败: {e}，使用降级解析。",
                UserWarning,
                stacklevel=2
            )
            return self._parse_fallback(response)

    def _extract_json(self, text: str) -> Optional[str]:
        """
        从文本中提取JSON字符串

        Args:
            text: 原始文本

        Returns:
            提取的JSON字符串，如果失败返回None
        """
        # 尝试直接解析
        try:
            json.loads(text)
            return text
        except json.JSONDecodeError:
            pass

        # 尝试查找JSON代码块
        json_pattern = r'```(?:json)?\s*([\s\S]*?)\s*```'
        matches = re.findall(json_pattern, text)
        for match in matches:
            try:
                json.loads(match.strip())
                return match.strip()
            except json.JSONDecodeError:
                continue

        # 尝试查找花括号包裹的JSON
        brace_pattern = r'\{[\s\S]*\}'
        matches = re.findall(brace_pattern, text)
        for match in matches:
            try:
                json.loads(match)
                return match
            except json.JSONDecodeError:
                continue

        return None

    def _parse_fallback(self, text: str) -> dict:
        """
        降级解析：当JSON解析失败时使用正则提取

        Args:
            text: 原始文本

        Returns:
            提取的数据字典
        """
        result = {
            "narrative": "",
            "basis": [],
            "evidence_items": [],
            "confidence": 0.5,
            "omission_hypotheses": [],
        }

        # 提取叙事部分（假设以"叙事"或"逆向叙事"开头）
        narrative_pattern = r'(?:narrative|逆向叙事|叙事)[:：]\s*["\']?([\s\S]*?)(?=["\']?\n|```|$)'
        narrative_match = re.search(narrative_pattern, text, re.IGNORECASE)
        if narrative_match:
            result["narrative"] = narrative_match.group(1).strip()

        # 提取置信度
        confidence_pattern = r'confidence[:：]\s*(\d+\.?\d*)'
        confidence_match = re.search(confidence_pattern, text, re.IGNORECASE)
        if confidence_match:
            result["confidence"] = float(confidence_match.group(1))

        # 如果叙事仍为空，使用整个文本
        if not result["narrative"]:
            result["narrative"] = text[:1000]

        return result

    def get_confidence_color(self, confidence: float) -> str:
        """
        根据置信度返回对应的颜色标识

        Args:
            confidence: 置信度（0-1）

        Returns:
            颜色标识：high/medium/low
        """
        if confidence >= 0.8:
            return "high"
        elif confidence >= 0.5:
            return "medium"
        else:
            return "low"

    def batch_generate(
        self,
        records: list[dict],
    ) -> list[ReverseNarrative]:
        """
        批量生成逆向叙事

        Args:
            records: 记录列表，每条记录包含 diagnosis, outcome, timeline

        Returns:
            ReverseNarrative列表
        """
        results = []
        for record in records:
            reverse_narrative = self.generate(
                diagnosis=record.get("diagnosis", ""),
                outcome=record.get("outcome", ""),
                timeline=record.get("timeline"),
            )
            results.append(reverse_narrative)

        return results
