"""
性能优化模块
提供解析器缓存、报告缓存、性能指标等功能
"""

import hashlib
import time
import threading
from collections import OrderedDict
from dataclasses import dataclass, field
from typing import Optional, Any, Callable, TypeVar, Generic
from functools import wraps

# ============== 性能指标 ==============

@dataclass
class PerformanceMetrics:
    """性能指标数据类"""
    # 解析器指标
    parser_cache_hits: int = 0
    parser_cache_misses: int = 0
    parser_total_time: float = 0.0
    parser_call_count: int = 0

    # 报告缓存指标
    report_cache_hits: int = 0
    report_cache_misses: int = 0
    report_total_time: float = 0.0
    report_call_count: int = 0

    # LLM调用指标
    llm_call_count: int = 0
    llm_total_time: float = 0.0
    llm_total_tokens: int = 0

    # 批处理指标
    batch_total_count: int = 0
    batch_processed_count: int = 0
    batch_failed_count: int = 0

    def get_cache_hit_rate(self, cache_type: str = "parser") -> float:
        """获取缓存命中率"""
        if cache_type == "parser":
            total = self.parser_cache_hits + self.parser_cache_misses
            if total == 0:
                return 0.0
            return self.parser_cache_hits / total
        elif cache_type == "report":
            total = self.report_cache_hits + self.report_cache_misses
            if total == 0:
                return 0.0
            return self.report_cache_hits / total
        return 0.0

    def get_average_time(self, metric_type: str = "parser") -> float:
        """获取平均处理时间"""
        if metric_type == "parser":
            if self.parser_call_count == 0:
                return 0.0
            return self.parser_total_time / self.parser_call_count
        elif metric_type == "report":
            if self.report_call_count == 0:
                return 0.0
            return self.report_total_time / self.report_call_count
        elif metric_type == "llm":
            if self.llm_call_count == 0:
                return 0.0
            return self.llm_total_time / self.llm_call_count
        return 0.0

    def to_dict(self) -> dict:
        """转换为字典"""
        return {
            "parser": {
                "cache_hit_rate": f"{self.get_cache_hit_rate('parser'):.2%}",
                "total_calls": self.parser_call_count,
                "cache_hits": self.parser_cache_hits,
                "cache_misses": self.parser_cache_misses,
                "avg_time_ms": f"{self.get_average_time('parser') * 1000:.2f}",
            },
            "report": {
                "cache_hit_rate": f"{self.get_cache_hit_rate('report'):.2%}",
                "total_calls": self.report_call_count,
                "cache_hits": self.report_cache_hits,
                "cache_misses": self.report_cache_misses,
                "avg_time_ms": f"{self.get_average_time('report') * 1000:.2f}",
            },
            "llm": {
                "total_calls": self.llm_call_count,
                "avg_time_ms": f"{self.get_average_time('llm') * 1000:.2f}",
                "total_tokens": self.llm_total_tokens,
            },
            "batch": {
                "total": self.batch_total_count,
                "processed": self.batch_processed_count,
                "failed": self.batch_failed_count,
            },
        }

    def reset(self) -> None:
        """重置所有指标"""
        self.parser_cache_hits = 0
        self.parser_cache_misses = 0
        self.parser_total_time = 0.0
        self.parser_call_count = 0
        self.report_cache_hits = 0
        self.report_cache_misses = 0
        self.report_total_time = 0.0
        self.report_call_count = 0
        self.llm_call_count = 0
        self.llm_total_time = 0.0
        self.llm_total_tokens = 0
        self.batch_total_count = 0
        self.batch_processed_count = 0
        self.batch_failed_count = 0


# 全局性能指标
_global_metrics = PerformanceMetrics()
_metrics_lock = threading.Lock()


def get_metrics() -> PerformanceMetrics:
    """获取全局性能指标"""
    return _global_metrics


def reset_metrics() -> None:
    """重置全局性能指标"""
    global _global_metrics
    with _metrics_lock:
        _global_metrics.reset()


# ============== LRU缓存 ==============

T = TypeVar('T')


class LRUCache(Generic[T]):
    """
    LRU（最近最少使用）缓存实现

    Args:
        max_size: 最大缓存条目数
    """

    def __init__(self, max_size: int = 100):
        self._max_size = max_size
        self._cache: OrderedDict[str, T] = OrderedDict()
        self._lock = threading.Lock()

    def get(self, key: str) -> Optional[T]:
        """
        获取缓存值

        Args:
            key: 缓存键

        Returns:
            缓存值，如果不存在返回None
        """
        with self._lock:
            if key in self._cache:
                # 移动到末尾（最近使用）
                self._cache.move_to_end(key)
                return self._cache[key]
            return None

    def set(self, key: str, value: T) -> None:
        """
        设置缓存值

        Args:
            key: 缓存键
            value: 缓存值
        """
        with self._lock:
            if key in self._cache:
                # 更新已存在的键
                self._cache.move_to_end(key)
                self._cache[key] = value
            else:
                # 添加新键
                if len(self._cache) >= self._max_size:
                    # 删除最旧的条目
                    self._cache.popitem(last=False)
                self._cache[key] = value

    def clear(self) -> None:
        """清空缓存"""
        with self._lock:
            self._cache.clear()

    def size(self) -> int:
        """获取当前缓存大小"""
        with self._lock:
            return len(self._cache)

    def max_size(self) -> int:
        """获取最大缓存大小"""
        return self._max_size

    def resize(self, new_max_size: int) -> None:
        """
        调整缓存大小

        Args:
            new_max_size: 新的最大缓存大小
        """
        with self._lock:
            self._max_size = new_max_size
            # 如果当前缓存超出新大小，删除最旧的条目
            while len(self._cache) > self._max_size:
                self._cache.popitem(last=False)


# ============== 缓存管理器 ==============

class CacheManager:
    """
    缓存管理器

    统一管理解析器缓存、报告缓存和性能指标
    """

    def __init__(self, cache_size: int = 100):
        """
        初始化缓存管理器

        Args:
            cache_size: 缓存大小
        """
        self._parser_cache: LRUCache[Any] = LRUCache(max_size=cache_size)
        self._report_cache: LRUCache[Any] = LRUCache(max_size=cache_size)
        self._cache_size = cache_size
        self._metrics = get_metrics()
        self._lock = threading.Lock()

    @staticmethod
    def _compute_key(text: str) -> str:
        """
        计算文本的缓存键

        Args:
            text: 原始文本

        Returns:
            MD5哈希作为缓存键
        """
        return hashlib.md5(text.encode('utf-8')).hexdigest()

    def get_parser_cache(self) -> LRUCache:
        """获取解析器缓存"""
        return self._parser_cache

    def get_report_cache(self) -> LRUCache:
        """获取报告缓存"""
        return self._report_cache

    def get_cached_parser_result(self, text: str) -> Optional[Any]:
        """
        获取解析器缓存结果

        Args:
            text: 病历文本

        Returns:
            缓存的解析结果，如果不存在返回None
        """
        key = self._compute_key(text)
        result = self._parser_cache.get(key)
        with self._lock:
            if result is not None:
                self._metrics.parser_cache_hits += 1
            else:
                self._metrics.parser_cache_misses += 1
        return result

    def set_cached_parser_result(self, text: str, result: Any) -> None:
        """
        设置解析器缓存结果

        Args:
            text: 病历文本
            result: 解析结果
        """
        key = self._compute_key(text)
        self._parser_cache.set(key, result)

    def get_cached_report(self, text: str) -> Optional[Any]:
        """
        获取报告缓存结果

        Args:
            text: 病历文本

        Returns:
            缓存的报告结果，如果不存在返回None
        """
        key = self._compute_key(text)
        result = self._report_cache.get(key)
        with self._lock:
            if result is not None:
                self._metrics.report_cache_hits += 1
            else:
                self._metrics.report_cache_misses += 1
        return result

    def set_cached_report(self, text: str, result: Any) -> None:
        """
        设置报告缓存结果

        Args:
            text: 病历文本
            result: 报告结果
        """
        key = self._compute_key(text)
        self._report_cache.set(key, result)

    def resize_cache(self, new_size: int) -> None:
        """
        调整所有缓存大小

        Args:
            new_size: 新的缓存大小
        """
        self._cache_size = new_size
        self._parser_cache.resize(new_size)
        self._report_cache.resize(new_size)

    def clear_all_cache(self) -> None:
        """清空所有缓存"""
        self._parser_cache.clear()
        self._report_cache.clear()

    def get_metrics(self) -> PerformanceMetrics:
        """获取性能指标"""
        return self._metrics

    def get_cache_stats(self) -> dict:
        """获取缓存统计信息"""
        return {
            "parser_cache": {
                "size": self._parser_cache.size(),
                "max_size": self._parser_cache.max_size(),
                "hit_rate": f"{self._metrics.get_cache_hit_rate('parser'):.2%}",
            },
            "report_cache": {
                "size": self._report_cache.size(),
                "max_size": self._report_cache.max_size(),
                "hit_rate": f"{self._metrics.get_cache_hit_rate('report'):.2%}",
            },
        }


# 全局缓存管理器
_cache_manager: Optional[CacheManager] = None


def get_cache_manager(cache_size: int = 100) -> CacheManager:
    """
    获取全局缓存管理器

    Args:
        cache_size: 缓存大小

    Returns:
        CacheManager实例
    """
    global _cache_manager
    if _cache_manager is None:
        _cache_manager = CacheManager(cache_size=cache_size)
    return _cache_manager


def reset_cache_manager() -> None:
    """重置全局缓存管理器"""
    global _cache_manager
    if _cache_manager is not None:
        _cache_manager.clear_all_cache()
    _cache_manager = None


# ============== 性能追踪装饰器 ==============

def track_performance(metric_type: str = "parser"):
    """
    性能追踪装饰器

    Args:
        metric_type: 指标类型（parser/report/llm）
    """
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        def wrapper(*args, **kwargs):
            metrics = get_metrics()
            start_time = time.time()

            try:
                result = func(*args, **kwargs)
                return result
            finally:
                elapsed = time.time() - start_time
                with _metrics_lock:
                    if metric_type == "parser":
                        metrics.parser_total_time += elapsed
                        metrics.parser_call_count += 1
                    elif metric_type == "report":
                        metrics.report_total_time += elapsed
                        metrics.report_call_count += 1
                    elif metric_type == "llm":
                        metrics.llm_total_time += elapsed
                        metrics.llm_call_count += 1

        return wrapper
    return decorator


def track_llm_call(tokens: int = 0):
    """
    LLM调用追踪装饰器

    Args:
        tokens: 使用的token数量
    """
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        def wrapper(*args, **kwargs):
            metrics = get_metrics()
            start_time = time.time()

            try:
                result = func(*args, **kwargs)
                return result
            finally:
                elapsed = time.time() - start_time
                with _metrics_lock:
                    metrics.llm_total_time += elapsed
                    metrics.llm_call_count += 1
                    metrics.llm_total_tokens += tokens

        return wrapper
    return decorator


# ============== 批处理优化 ==============

def batch_process(
    items: list,
    batch_size: int,
    processor: Callable,
    progress_callback: Optional[Callable[[int, int], None]] = None,
) -> list:
    """
    批处理函数

    Args:
        items: 待处理项目列表
        batch_size: 批大小
        processor: 处理函数，接收一个项目列表，返回结果列表
        progress_callback: 进度回调函数，接收(current, total)

    Returns:
        所有处理结果
    """
    results = []
    total = len(items)

    for i in range(0, total, batch_size):
        batch = items[i:i + batch_size]
        batch_results = processor(batch)
        results.extend(batch_results)

        if progress_callback:
            progress_callback(min(i + batch_size, total), total)

    return results


class BatchProcessor:
    """
    批处理器

    用于分批调用LLM API，避免超时
    """

    def __init__(self, batch_size: int = 10, delay: float = 0.5):
        """
        初始化批处理器

        Args:
            batch_size: 每批处理的数量
            delay: 批处理之间的延迟（秒）
        """
        self._batch_size = batch_size
        self._delay = delay
        self._metrics = get_metrics()

    def process_batch(
        self,
        items: list,
        processor: Callable,
        progress_callback: Optional[Callable[[int, int], None]] = None,
    ) -> list:
        """
        分批处理

        Args:
            items: 待处理项目列表
            processor: 处理函数，处理单个项目
            progress_callback: 进度回调

        Returns:
            处理结果列表
        """
        results = []
        total = len(items)
        self._metrics.batch_total_count = total

        for i in range(0, total, self._batch_size):
            batch = items[i:i + self._batch_size]

            for item in batch:
                try:
                    result = processor(item)
                    results.append(result)
                    self._metrics.batch_processed_count += 1
                except Exception as e:
                    # 批处理中的单条失败不影响整体
                    results.append({"error": str(e), "item": item})
                    self._metrics.batch_failed_count += 1

            if progress_callback:
                progress_callback(min(i + self._batch_size, total), total)

            # 批次之间添加延迟，避免API限流
            if i + self._batch_size < total and self._delay > 0:
                time.sleep(self._delay)

        return results

    @property
    def batch_size(self) -> int:
        """获取批大小"""
        return self._batch_size

    @batch_size.setter
    def batch_size(self, value: int) -> None:
        """设置批大小"""
        if value > 0:
            self._batch_size = value
