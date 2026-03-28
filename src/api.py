"""
FastAPI Web 服务
支持单条病历实时分析和批量分析
"""

import os
import logging
import time
import uuid
from datetime import datetime
from typing import Optional
from fastapi import FastAPI, HTTPException, BackgroundTasks, Request
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware
from pydantic import BaseModel, Field

from .analyzer import EMRAnalyzer, ValidationError, create_analyzer
from .models import AnalysisReport

# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


# ============== Request Logging Middleware ==============


class RequestLoggingMiddleware(BaseHTTPMiddleware):
    """请求日志中间件"""

    async def dispatch(self, request: Request, call_next):
        # 生成请求ID
        request_id = str(uuid.uuid4())[:8]
        request.state.request_id = request_id

        # 记录请求开始
        start_time = time.time()
        logger.info(
            f"[{request_id}] {request.method} {request.url.path} - "
            f"Client: {request.client.host if request.client else 'unknown'} - "
            f"Started"
        )

        # 处理请求
        try:
            response = await call_next(request)
            process_time = time.time() - start_time

            # 记录请求完成
            logger.info(
                f"[{request_id}] {request.method} {request.url.path} - "
                f"Status: {response.status_code} - "
                f"Duration: {process_time:.3f}s"
            )

            # 添加响应头
            response.headers["X-Request-ID"] = request_id
            response.headers["X-Process-Time"] = f"{process_time:.3f}"

            return response

        except Exception as e:
            process_time = time.time() - start_time
            logger.error(
                f"[{request_id}] {request.method} {request.url.path} - "
                f"Error: {str(e)} - Duration: {process_time:.3f}s",
                exc_info=True
            )
            raise

# 全局分析器实例
_analyzer: Optional[EMRAnalyzer] = None

# 报告存储（内存缓存）
_report_storage: dict[str, dict] = {}

# ============== Request/Response Models ==============


class AnalyzeRequest(BaseModel):
    """单条病历分析请求"""
    text: str = Field(..., min_length=10, description="病历文本（至少10个字符）")
    use_mock: Optional[bool] = Field(True, description="是否使用模拟模式")
    model_name: Optional[str] = Field("gpt-4", description="使用的模型名称")
    temperature: Optional[float] = Field(0.7, ge=0.0, le=2.0, description="生成温度参数")


class BatchAnalyzeRequest(BaseModel):
    """批量病历分析请求"""
    records: list[str] = Field(..., min_length=1, description="病历文本列表")
    use_mock: Optional[bool] = Field(True, description="是否使用模拟模式")
    model_name: Optional[str] = Field("gpt-4", description="使用的模型名称")
    temperature: Optional[float] = Field(0.7, ge=0.0, le=2.0, description="生成温度参数")


class AnalyzeResponse(BaseModel):
    """分析响应"""
    success: bool
    report_id: str
    message: str
    report: Optional[dict] = None


class BatchAnalyzeResponse(BaseModel):
    """批量分析响应"""
    success: bool
    total: int
    succeeded: int
    failed: int
    processing_time: float
    reports: list[dict]


class HealthResponse(BaseModel):
    """健康检查响应"""
    status: str
    timestamp: str
    analyzer_initialized: bool
    stored_reports: int
    version: str = "1.0.0"
    mock_mode: bool = True


class ErrorResponse(BaseModel):
    """错误响应"""
    error: str
    detail: str
    timestamp: str


# ============== Custom Exceptions ==============


class ParseError(Exception):
    """解析错误"""
    pass


class LLMError(Exception):
    """LLM调用错误"""
    pass


# ============== Error Handlers ==============


def register_error_handlers(app: FastAPI) -> None:
    """注册全局异常处理器"""

    @app.exception_handler(ValidationError)
    async def validation_error_handler(request: Request, exc: ValidationError):
        return JSONResponse(
            status_code=400,
            content={
                "error": "ValidationError",
                "detail": str(exc),
                "timestamp": datetime.now().isoformat(),
            },
        )

    @app.exception_handler(ParseError)
    async def parse_error_handler(request: Request, exc: ParseError):
        return JSONResponse(
            status_code=422,
            content={
                "error": "ParseError",
                "detail": str(exc),
                "timestamp": datetime.now().isoformat(),
            },
        )

    @app.exception_handler(LLMError)
    async def llm_error_handler(request: Request, exc: LLMError):
        return JSONResponse(
            status_code=503,
            content={
                "error": "LLMError",
                "detail": str(exc),
                "timestamp": datetime.now().isoformat(),
            },
        )

    @app.exception_handler(Exception)
    async def general_error_handler(request: Request, exc: Exception):
        logger.error(f"Unhandled exception: {exc}", exc_info=True)
        return JSONResponse(
            status_code=500,
            content={
                "error": "InternalServerError",
                "detail": "服务器内部错误，请稍后重试",
                "timestamp": datetime.now().isoformat(),
            },
        )


# ============== Helper Functions ==============


def get_analyzer() -> EMRAnalyzer:
    """获取或创建分析器实例"""
    global _analyzer
    if _analyzer is None:
        api_key = os.getenv("OPENAI_API_KEY")
        _analyzer = create_analyzer(api_key=api_key, use_mock=True)
    return _analyzer


def store_report(report: AnalysisReport) -> str:
    """存储报告到内存"""
    report_id = report.report_id or str(hash(report.created_at.isoformat()))
    _report_storage[report_id] = report.to_dict()
    return report_id


def get_report(report_id: str) -> Optional[dict]:
    """获取报告"""
    return _report_storage.get(report_id)


def analyze_record_background(record_text: str, use_mock: bool, model_name: str, temperature: float) -> dict:
    """后台分析任务"""
    analyzer = EMRAnalyzer(
        api_key=os.getenv("OPENAI_API_KEY"),
        model_name=model_name,
        temperature=temperature,
        use_mock=use_mock,
    )
    report = analyzer.analyze_medical_record(record_text)
    return report.to_dict()


# ============== API Endpoints ==============


def create_app() -> FastAPI:
    """创建FastAPI应用"""
    app = FastAPI(
        title="病历逆向叙事生成器 API",
        description="""
从出院病历的结局倒推重写完整叙事，与原始正向病历对比，标记遗漏线索。

## 功能特性

- **单条分析**：提交单份病历文本，获取完整的逆向叙事分析
- **批量分析**：一次性提交多条病历进行批量处理
- **报告管理**：存储、查询、列出和清空分析报告
- **错误处理**：完善的异常处理和重试机制
- **请求日志**：完整的请求日志记录，便于调试和监控

## 使用说明

### 1. 单条分析流程

```
1. POST /analyze - 提交病历文本
2. 获取返回的 report_id
3. GET /report/{report_id} - 根据ID查询完整报告
```

### 2. 批量分析流程

```
1. POST /analyze/batch - 提交多条病历
2. 直接获取所有分析结果
```

### 3. 健康检查

```
GET /health - 检查服务状态
```

## 错误处理

- **400**: 输入验证错误
- **404**: 报告不存在
- **422**: 解析错误
- **500**: 服务器内部错误
- **503**: LLM服务不可用（已启用降级模拟模式）

## 重试机制

LLM API调用失败时会自动重试最多3次，采用指数退避策略。
        """,
        version="1.0.0",
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_tags=[
            {"name": "系统", "description": "系统状态和健康检查"},
            {"name": "分析", "description": "病历分析接口"},
            {"name": "查询", "description": "报告查询接口"},
            {"name": "管理", "description": "报告管理接口"},
        ],
    )

    # 注册中间件
    app.add_middleware(RequestLoggingMiddleware)

    # 注册异常处理器
    register_error_handlers(app)

    # 健康检查
    @app.get("/health", response_model=HealthResponse, tags=["系统"])
    async def health_check():
        """
        健康检查接口

        检查服务状态、版本信息和mock模式。

        **返回值:**
        - `status`: 服务状态
        - `timestamp`: 当前时间戳
        - `analyzer_initialized`: 分析器是否已初始化
        - `stored_reports`: 已存储的报告数量
        - `version`: API版本号
        - `mock_mode`: 是否使用模拟模式（无API Key时自动启用）
        """
        return HealthResponse(
            status="healthy",
            timestamp=datetime.now().isoformat(),
            analyzer_initialized=_analyzer is not None,
            stored_reports=len(_report_storage),
            version="1.0.0",
            mock_mode=not bool(os.getenv("OPENAI_API_KEY")),
        )

    # 单条分析
    @app.post("/analyze", response_model=AnalyzeResponse, tags=["分析"])
    async def analyze(
        request: AnalyzeRequest,
        background_tasks: BackgroundTasks,
    ):
        """
        单条病历分析接口

        提交病历文本进行逆向叙事分析，返回完整分析报告。

        **请求体:**
        - `text`: 病历文本（至少10个字符）
        - `use_mock`: 是否使用模拟模式（默认True）
        - `model_name`: 使用的模型名称（默认gpt-4）
        - `temperature`: 生成温度参数（默认0.7）

        **返回值:**
        - `success`: 是否成功
        - `report_id`: 报告ID（可用于查询）
        - `message`: 状态消息
        - `report`: 完整分析报告

        **错误码:**
        - 400: 输入验证失败（文本过短等）
        - 500: 服务器内部错误
        - 503: LLM服务不可用
        """
        try:
            analyzer = get_analyzer()
            logger.info(f"Received analysis request, text length: {len(request.text)}")

            # 执行分析
            report = analyzer.analyze_medical_record(request.text)

            # 存储报告
            report_id = store_report(report)

            logger.info(f"Analysis completed, report_id: {report_id}")

            return AnalyzeResponse(
                success=True,
                report_id=report_id,
                message="分析成功",
                report=report.to_dict(),
            )

        except ValidationError as e:
            logger.warning(f"Validation error: {e}")
            raise
        except Exception as e:
            logger.error(f"Analysis error: {e}", exc_info=True)
            raise

    # 批量分析
    @app.post("/analyze/batch", response_model=BatchAnalyzeResponse, tags=["分析"])
    async def analyze_batch(request: BatchAnalyzeRequest):
        """
        批量病历分析接口

        提交多条病历文本进行批量分析，适合大量病历的离线处理。

        **请求体:**
        - `records`: 病历文本列表（至少1条）
        - `use_mock`: 是否使用模拟模式（默认True）
        - `model_name`: 使用的模型名称（默认gpt-4）
        - `temperature`: 生成温度参数（默认0.7）

        **返回值:**
        - `success`: 是否成功
        - `total`: 提交的总数
        - `succeeded`: 成功数量
        - `failed`: 失败数量
        - `processing_time`: 处理耗时（秒）
        - `reports`: 所有分析报告列表

        **注意:**
        - 批量分析会逐条处理，设置合理的timeout
        - 建议单批次不超过50条病历
        """
        try:
            analyzer = get_analyzer()
            total = len(request.records)
            logger.info(f"Received batch analysis request, total records: {total}")

            start_time = datetime.now()

            # 执行批量分析
            reports = analyzer.analyze_medical_record_batch(request.records)

            # 计算统计
            succeeded = len([r for r in reports if r.report_id and not r.report_id.startswith("ERROR_")])
            failed = total - succeeded

            # 存储报告
            report_ids = []
            for report in reports:
                if report.report_id:
                    report_ids.append(store_report(report))

            processing_time = (datetime.now() - start_time).total_seconds()

            logger.info(f"Batch analysis completed, succeeded: {succeeded}, failed: {failed}")

            return BatchAnalyzeResponse(
                success=True,
                total=total,
                succeeded=succeeded,
                failed=failed,
                processing_time=processing_time,
                reports=[r.to_dict() for r in reports],
            )

        except ValidationError as e:
            logger.warning(f"Validation error in batch: {e}")
            raise
        except Exception as e:
            logger.error(f"Batch analysis error: {e}", exc_info=True)
            raise

    # 获取报告
    @app.get("/report/{report_id}", tags=["查询"])
    async def get_analysis_report(report_id: str):
        """
        获取分析报告

        根据报告ID获取之前生成的分析报告。

        **路径参数:**
        - `report_id`: 报告ID（从 /analyze 接口获取）

        **返回值:**
        - 完整的分析报告，包含：
          - `report_id`: 报告ID
          - `patient_id`: 患者ID
          - `admission_date`: 入院日期
          - `discharge_date`: 出院日期
          - `diagnosis`: 诊断信息
          - `timeline`: 临床事件时间线
          - `reverse_narrative`: 逆向叙事
          - `diff_result`: 差异分析结果
          - `suggestions`: 综合建议

        **错误码:**
        - 404: 报告不存在或已过期
        """
        report = get_report(report_id)
        if report is None:
            raise HTTPException(status_code=404, detail="报告不存在或已过期")
        return report

    # 列出所有报告ID
    @app.get("/reports", tags=["查询"])
    async def list_reports():
        """
        列出所有已存储的报告ID

        返回所有已存储的分析报告ID列表。

        **返回值:**
        - `total`: 报告总数
        - `report_ids`: 报告ID列表

        **注意:**
        - 报告存储在内存中，重启服务后会清空
        """
        return {
            "total": len(_report_storage),
            "report_ids": list(_report_storage.keys()),
        }

    # 清空报告存储
    @app.delete("/reports", tags=["管理"])
    async def clear_reports():
        """
        清空所有已存储的报告

        谨慎使用，将删除所有缓存的报告。

        **返回值:**
        - `success`: 操作是否成功
        - `message`: 操作结果消息

        **注意:**
        - 此操作不可恢复
        - 会立即清空内存中的所有报告
        """
        global _report_storage
        count = len(_report_storage)
        _report_storage = {}
        return {
            "success": True,
            "message": f"已清空 {count} 份报告",
        }

    return app


# 创建应用实例
app = create_app()


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
