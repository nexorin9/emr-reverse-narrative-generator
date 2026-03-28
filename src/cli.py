"""
命令行批量分析工具
支持 CSV/JSON 文件导入，提供批量病历分析功能
"""

import argparse
import json
import sys
import os
import time
from pathlib import Path
from typing import Optional

import colorama
from tqdm import tqdm

from .analyzer import EMRAnalyzer, create_analyzer
from .models import AnalysisReport

# 初始化 colorama
colorama.init(autoreset=True)

# 颜色定义
class Colors:
    HEADER = colorama.Fore.CYAN + colorama.Style.BRIGHT
    SUCCESS = colorama.Fore.GREEN + colorama.Style.BRIGHT
    WARNING = colorama.Fore.YELLOW + colorama.Style.BRIGHT
    ERROR = colorama.Fore.RED + colorama.Style.BRIGHT
    INFO = colorama.Fore.BLUE + colorama.Style.BRIGHT
    DIM = colorama.Fore.WHITE + colorama.Style.DIM
    BOLD = colorama.Style.BRIGHT
    MAGENTA = colorama.Fore.MAGENTA + colorama.Style.BRIGHT


def print_success(msg: str) -> None:
    """打印成功消息（绿色）"""
    print(f"{Colors.SUCCESS}✓ {msg}{colorama.Style.RESET_ALL}")


def print_error(msg: str) -> None:
    """打印错误消息（红色）"""
    print(f"{Colors.ERROR}✗ {msg}{colorama.Style.RESET_ALL}", file=sys.stderr)


def print_warning(msg: str) -> None:
    """打印警告消息（黄色）"""
    print(f"{Colors.WARNING}⚠ {msg}{colorama.Style.RESET_ALL}", file=sys.stderr)


def print_info(msg: str) -> None:
    """打印信息消息（蓝色）"""
    print(f"{Colors.INFO}ℹ {msg}{colorama.Style.RESET_ALL}")


def print_header(msg: str) -> None:
    """打印标题消息（青色加粗）"""
    print(f"\n{Colors.HEADER}{msg}{colorama.Style.RESET_ALL}")


def print_dim(msg: str) -> None:
    """打印暗淡消息"""
    print(f"{Colors.DIM}{msg}{colorama.Style.RESET_ALL}")


def add_arguments() -> argparse.ArgumentParser:
    """
    添加命令行参数解析

    Returns:
        ArgumentParser: 配置好的参数解析器
    """
    parser = argparse.ArgumentParser(
        prog="emr-analyzer",
        description="病历逆向叙事分析器 - 从出院病历的结局倒推重写完整叙事",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例用法:
  # 分析单个病历文本
  echo "患者入院..." | python -m src.cli --input - --format json

  # 从 JSON 文件批量分析
  python -m src.cli --input records.json --output results/

  # 从 CSV 文件批量分析
  python -m src.cli --input records.csv --output results/ --format csv

  # 指定 API 密钥
  python -m src.cli --input records.json --api-key sk-xxx

  # 指定输出格式
  python -m src.cli --input records.json --output results.json --format json
        """
    )

    parser.add_argument(
        "--input", "-i",
        required=True,
        help="输入文件路径（CSV/JSON）或 '-' 表示从标准输入读取"
    )

    parser.add_argument(
        "--output", "-o",
        default=".",
        help="输出目录或文件路径（默认: 当前目录）"
    )

    parser.add_argument(
        "--format", "-f",
        choices=["json", "csv"],
        default="json",
        help="输出格式（默认: json）"
    )

    parser.add_argument(
        "--api-key",
        default=None,
        help="OpenAI API 密钥（也可通过 OPENAI_API_KEY 环境变量设置）"
    )

    parser.add_argument(
        "--model",
        default="gpt-4",
        help="使用的模型名称（默认: gpt-4）"
    )

    parser.add_argument(
        "--temperature",
        type=float,
        default=0.7,
        help="生成温度参数（默认: 0.7）"
    )

    parser.add_argument(
        "--use-mock",
        action="store_true",
        default=False,
        help="使用模拟模式（不调用真实 API）"
    )

    parser.add_argument(
        "--verbose", "-v",
        action="store_true",
        help="显示详细输出"
    )

    parser.add_argument(
        "--quiet", "-q",
        action="store_true",
        help="静默模式（只输出错误）"
    )

    parser.add_argument(
        "--text-column",
        default="text",
        help="CSV 文件中病历文本列的列名（默认: text）"
    )

    parser.add_argument(
        "--batch-size",
        type=int,
        default=10,
        help="批处理大小（默认: 10）"
    )

    parser.add_argument(
        "--cache-size",
        type=int,
        default=100,
        help="缓存大小（默认: 100）"
    )

    parser.add_argument(
        "--no-cache",
        action="store_true",
        default=False,
        help="禁用缓存"
    )

    parser.add_argument(
        "--show-metrics",
        action="store_true",
        default=False,
        help="显示性能指标"
    )

    return parser


def load_records_from_csv(path: str, text_column: str = "text") -> list[str]:
    """
    从 CSV 文件加载病历记录

    Args:
        path: CSV 文件路径
        text_column: 病历文本列的列名

    Returns:
        病历文本列表

    Raises:
        FileNotFoundError: 文件不存在
        ValueError: 文件格式错误
    """
    import csv

    if path == "-":
        import sys
        content = sys.stdin.read()
        import io
        reader = csv.DictReader(io.StringIO(content))
    else:
        file_path = Path(path)
        if not file_path.exists():
            raise FileNotFoundError(f"文件不存在: {path}")

        with open(file_path, "r", encoding="utf-8") as f:
            reader = csv.DictReader(f)

    records = []
    for row in reader:
        if text_column in row and row[text_column].strip():
            records.append(row[text_column].strip())

    if not records:
        raise ValueError(f"CSV 文件中未找到文本列 '{text_column}' 或文件为空")

    return records


def load_records_from_json(path: str) -> list[str]:
    """
    从 JSON 文件加载病历记录

    Args:
        path: JSON 文件路径

    Returns:
        病历文本列表

    Raises:
        FileNotFoundError: 文件不存在
        ValueError: 文件格式错误
    """
    if path == "-":
        import sys
        content = sys.stdin.read()
        data = json.loads(content)
    else:
        file_path = Path(path)
        if not file_path.exists():
            raise FileNotFoundError(f"文件不存在: {path}")

        with open(file_path, "r", encoding="utf-8") as f:
            data = json.load(f)

    # 支持多种 JSON 格式
    if isinstance(data, list):
        # 直接是数组，每个元素可能是字符串或对象
        records = []
        for item in data:
            if isinstance(item, str):
                records.append(item)
            elif isinstance(item, dict):
                # 尝试从对象中提取文本
                if "text" in item:
                    records.append(item["text"])
                elif "content" in item:
                    records.append(item["content"])
                elif "record" in item:
                    records.append(item["record"])
                elif "medical_record" in item:
                    records.append(item["medical_record"])
                else:
                    # 尝试将整个对象转为字符串
                    records.append(json.dumps(item, ensure_ascii=False))
        return records

    elif isinstance(data, dict):
        # 是对象，尝试提取记录列表
        # 常见的键名
        for key in ["records", "data", "items", "medical_records", "病历"]:
            if key in data and isinstance(data[key], list):
                return load_records_from_json_from_list(data[key])

        # 如果只有一个记录
        if "text" in data:
            return [data["text"]]

        # 尝试将整个对象转为字符串
        return [json.dumps(data, ensure_ascii=False)]

    raise ValueError(f"不支持的 JSON 格式")


def load_records_from_json_from_list(items: list) -> list[str]:
    """从 JSON 列表中提取病历文本"""
    records = []
    for item in items:
        if isinstance(item, str):
            records.append(item)
        elif isinstance(item, dict):
            if "text" in item:
                records.append(item["text"])
            elif "content" in item:
                records.append(item["content"])
            elif "record" in item:
                records.append(item["record"])
            elif "medical_record" in item:
                records.append(item["medical_record"])
            else:
                records.append(json.dumps(item, ensure_ascii=False))
    return records


def save_report(reports: list[AnalysisReport], output_path: str, format: str = "json") -> None:
    """
    保存分析报告

    Args:
        reports: 分析报告列表
        output_path: 输出路径（目录或文件）
        format: 输出格式（json 或 csv）
    """
    output_path = Path(output_path)

    if format == "json":
        _save_report_json(reports, output_path)
    elif format == "csv":
        _save_report_csv(reports, output_path)


def _save_report_json(reports: list[AnalysisReport], output_path: Path) -> None:
    """保存为 JSON 格式"""
    # 如果是目录，生成默认文件名
    if output_path.is_dir() or not output_path.suffix:
        output_path = output_path / "analysis_results.json"

    # 转换为字典列表
    reports_data = [report.to_dict() for report in reports]

    # 添加元信息
    output_data = {
        "total_records": len(reports),
        "successful_count": sum(1 for r in reports if r.suggestions and "分析失败" not in r.suggestions[0]),
        "failed_count": sum(1 for r in reports if r.suggestions and "分析失败" in r.suggestions[0]),
        "reports": reports_data
    }

    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(output_data, f, ensure_ascii=False, indent=2)

    print_success(f"结果已保存到: {output_path}")


def _save_report_csv(reports: list[AnalysisReport], output_path: Path) -> None:
    """保存为 CSV 格式"""
    import csv

    # 如果是目录，生成默认文件名
    if output_path.is_dir() or not output_path.suffix:
        output_path = output_path / "analysis_results.csv"

    with open(output_path, "w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)

        # 写入表头
        writer.writerow([
            "报告ID",
            "患者ID",
            "诊断",
            "出院结局",
            "逆向叙事置信度",
            "遗漏线索数",
            "高置信度遗漏数",
            "建议数量",
            "处理时间(秒)",
            "创建时间",
            "主要建议"
        ])

        # 写入数据
        for report in reports:
            high_conf_omissions = report.diff_result.get_high_confidence_omissions(0.7)

            writer.writerow([
                report.report_id,
                report.record.patient_id,
                report.record.diagnosis,
                report.record.discharge_outcome,
                f"{report.reverse_narrative.confidence:.2f}",
                len(report.diff_result.omissions),
                len(high_conf_omissions),
                len(report.suggestions),
                f"{report.processing_time:.2f}",
                report.created_at.strftime("%Y-%m-%d %H:%M:%S"),
                "; ".join(report.suggestions[:3]) if report.suggestions else ""
            ])

    print_success(f"结果已保存到: {output_path}")


def run_batch_analysis(args) -> list[AnalysisReport]:
    """
    执行批量分析

    Args:
        args: 命令行参数

    Returns:
        分析报告列表
    """
    # 加载记录
    input_path = args.input
    if input_path == "-":
        # 从标准输入读取
        content = sys.stdin.read()
        if args.format == "json":
            records = load_records_from_json("-")
        else:
            records = load_records_from_csv("-", args.text_column)
    elif input_path.lower().endswith(".csv"):
        records = load_records_from_csv(input_path, args.text_column)
    elif input_path.lower().endswith(".json"):
        records = load_records_from_json(input_path)
    else:
        raise ValueError(f"不支持的文件格式: {input_path}，仅支持 .csv 和 .json")

    if not records:
        print_warning("未找到任何病历记录")
        return []

    print_success(f"已加载 {len(records)} 条病历记录")

    # 创建分析器
    api_key = args.api_key or os.environ.get("OPENAI_API_KEY")
    enable_cache = not args.no_cache
    analyzer = create_analyzer(
        api_key=api_key,
        model_name=args.model,
        temperature=args.temperature,
        use_mock=args.use_mock or not api_key,
        cache_size=args.cache_size,
        enable_cache=enable_cache,
        enable_metrics=args.show_metrics,
    )

    if not args.quiet:
        mode = "模拟模式" if args.use_mock or not api_key else "API 模式"
        cache_info = f"缓存已启用(大小:{args.cache_size})" if enable_cache else "缓存已禁用"
        print_info(f"分析器初始化完成（{mode}，{cache_info}）")

    # 执行批量分析（带进度条）
    start_time = time.time()
    if not args.quiet:
        print_header(f"开始分析 {len(records)} 条病历...")

    reports = []
    with tqdm(
        total=len(records),
        desc=f"{Colors.INFO}分析进度",
        unit="条",
        disable=args.quiet,
        bar_format="{l_bar}{bar}| {n_fmt}/{total_fmt} [{elapsed}<{remaining}, {rate_inv}s/条]"
    ) as pbar:
        for record_text in records:
            try:
                report = analyzer.analyze_medical_record(record_text)
                reports.append(report)
            except Exception as e:
                if args.verbose:
                    print_error(f"分析失败: {e}")
            pbar.update(1)

    elapsed_time = time.time() - start_time

    if not args.quiet:
        print_success(f"分析完成！耗时: {elapsed_time:.2f} 秒")

    # 显示性能指标
    if args.show_metrics and analyzer.get_metrics():
        print_header("性能指标")
        metrics = analyzer.get_metrics()
        metrics_dict = metrics.to_dict()

        print(f"{Colors.DIM}{'─' * 60}{colorama.Style.RESET_ALL}")
        print(f"{Colors.BOLD}解析器:{colorama.Style.RESET_ALL}")
        print(f"  {Colors.INFO}缓存命中率:{colorama.Style.RESET_ALL} {metrics_dict['parser']['cache_hit_rate']}")
        print(f"  {Colors.INFO}总调用:{colorama.Style.RESET_ALL} {metrics_dict['parser']['total_calls']}")
        print(f"  {Colors.INFO}平均时间:{colorama.Style.RESET_ALL} {metrics_dict['parser']['avg_time_ms']}")
        print(f"{Colors.BOLD}报告缓存:{colorama.Style.RESET_ALL}")
        print(f"  {Colors.INFO}缓存命中率:{colorama.Style.RESET_ALL} {metrics_dict['report']['cache_hit_rate']}")
        print(f"  {Colors.INFO}总调用:{colorama.Style.RESET_ALL} {metrics_dict['report']['total_calls']}")
        print(f"  {Colors.INFO}平均时间:{colorama.Style.RESET_ALL} {metrics_dict['report']['avg_time_ms']}")
        print(f"{Colors.BOLD}LLM:{colorama.Style.RESET_ALL}")
        print(f"  {Colors.INFO}总调用:{colorama.Style.RESET_ALL} {metrics_dict['llm']['total_calls']}")
        print(f"  {Colors.INFO}平均时间:{colorama.Style.RESET_ALL} {metrics_dict['llm']['avg_time_ms']}")
        print(f"{Colors.DIM}{'─' * 60}{colorama.Style.RESET_ALL}")

        cache_stats = analyzer.get_cache_stats()
        print(f"\n{Colors.BOLD}缓存统计:{colorama.Style.RESET_ALL}")
        print(f"  {Colors.INFO}解析器缓存:{colorama.Style.RESET_ALL} {cache_stats['parser_cache']['size']}/{cache_stats['parser_cache']['max_size']}")
        print(f"  {Colors.INFO}报告缓存:{colorama.Style.RESET_ALL} {cache_stats['report_cache']['size']}/{cache_stats['report_cache']['max_size']}")

    return reports


def print_summary(reports: list[AnalysisReport], verbose: bool = False) -> None:
    """
    打印分析摘要

    Args:
        reports: 分析报告列表
        verbose: 是否显示详细信息
    """
    if not reports:
        print_warning("没有可显示的分析报告")
        return

    total = len(reports)
    successful = sum(1 for r in reports if r.suggestions and "分析失败" not in r.suggestions[0])
    failed = total - successful

    total_time = sum(r.processing_time for r in reports)
    avg_time = total_time / total if total > 0 else 0

    high_conf_count = 0
    total_omissions = 0

    for r in reports:
        high_conf_count += len(r.diff_result.get_high_confidence_omissions(0.7))
        total_omissions += len(r.diff_result.omissions)

    print(f"\n{Colors.HEADER}{'═' * 60}{colorama.Style.RESET_ALL}")
    print(f"{Colors.HEADER}{Colors.BOLD}批量分析摘要{colorama.Style.RESET_ALL}")
    print(f"{Colors.HEADER}{'═' * 60}{colorama.Style.RESET_ALL}")
    print(f"{Colors.BOLD}总记录数:{colorama.Style.RESET_ALL}        {Colors.INFO}{total}{colorama.Style.RESET_ALL}")
    print(f"{Colors.BOLD}成功:{colorama.Style.RESET_ALL}            {Colors.SUCCESS}{successful}{colorama.Style.RESET_ALL}")
    print(f"{Colors.BOLD}失败:{colorama.Style.RESET_ALL}            {Colors.ERROR}{failed}{colorama.Style.RESET_ALL}")
    print(f"{Colors.BOLD}总处理时间:{colorama.Style.RESET_ALL}      {avg_time:.2f} 秒")
    print(f"{Colors.BOLD}平均处理时间:{colorama.Style.RESET_ALL}    {avg_time:.2f} 秒/条")
    print(f"{Colors.BOLD}高置信度遗漏线索:{colorama.Style.RESET_ALL} {Colors.WARNING}{high_conf_count}{colorama.Style.RESET_ALL}")
    print(f"{Colors.BOLD}总遗漏线索:{colorama.Style.RESET_ALL}      {Colors.INFO}{total_omissions}{colorama.Style.RESET_ALL}")
    print(f"{Colors.HEADER}{'═' * 60}{colorama.Style.RESET_ALL}")

    if verbose:
        print(f"\n{Colors.BOLD}详细结果:{colorama.Style.RESET_ALL}")
        print(f"{Colors.DIM}{'─' * 60}{colorama.Style.RESET_ALL}")
        for i, report in enumerate(reports, 1):
            is_success = "分析失败" not in (report.suggestions[0] if report.suggestions else "")
            status = f"{Colors.SUCCESS}✓{colorama.Style.RESET_ALL}" if is_success else f"{Colors.ERROR}✗{colorama.Style.RESET_ALL}"
            confidence = report.reverse_narrative.confidence
            conf_color = Colors.SUCCESS if confidence >= 0.7 else Colors.WARNING if confidence >= 0.4 else Colors.ERROR
            print(f"{i}. [{status}] {Colors.BOLD}{report.record.patient_id}{colorama.Style.RESET_ALL} | "
                  f"{Colors.INFO}诊断: {report.record.diagnosis[:30]}...{colorama.Style.RESET_ALL} | "
                  f"{Colors.WARNING}遗漏: {len(report.diff_result.omissions)}{colorama.Style.RESET_ALL} | "
                  f"置信度: {conf_color}{confidence:.2f}{colorama.Style.RESET_ALL}")


def main() -> int:
    """
    CLI 主入口函数

    Returns:
        退出码（0 表示成功，非 0 表示失败）
    """
    parser = add_arguments()
    args = parser.parse_args()

    try:
        # 执行批量分析
        reports = run_batch_analysis(args)

        if not reports:
            return 0

        # 打印摘要
        if not args.quiet:
            print_summary(reports, verbose=args.verbose)

        # 保存报告
        save_report(reports, args.output, args.format)

        print_success("所有任务完成！")
        return 0

    except FileNotFoundError as e:
        print_error(f"文件未找到: {e}")
        return 1
    except ValueError as e:
        print_error(f"参数错误: {e}")
        return 1
    except KeyboardInterrupt:
        print_warning("\n操作已取消")
        return 130
    except Exception as e:
        print_error(f"未知错误: {e}")
        if args.verbose:
            import traceback
            traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main())
