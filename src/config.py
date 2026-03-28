"""
配置管理模块
从环境变量加载配置，支持 .env 文件
"""

import os
from pathlib import Path
from dataclasses import dataclass, field
from typing import Optional, Any
from functools import lru_cache

# 尝试导入 dotenv
try:
    from dotenv import load_dotenv
    DOTENV_AVAILABLE = True
except ImportError:
    DOTENV_AVAILABLE = False


@dataclass
class Config:
    """配置数据类"""
    # OpenAI API 配置
    openai_api_key: str = ""
    openai_model_name: str = "gpt-4"
    openai_temperature: float = 0.7
    openai_max_tokens: int = 2000
    openai_base_url: Optional[str] = None

    # 应用设置
    app_host: str = "0.0.0.0"
    app_port: int = 8000
    debug: bool = False

    # 缓存设置
    cache_size: int = 100

    # 日志设置
    log_level: str = "INFO"
    log_format: str = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"

    def __post_init__(self):
        """类型转换和默认值处理"""
        # 布尔值转换
        if isinstance(self.debug, str):
            self.debug = self.debug.lower() in ('true', '1', 'yes', 'on')
        if isinstance(self.openai_temperature, str):
            self.openai_temperature = float(self.openai_temperature)
        if isinstance(self.openai_max_tokens, str):
            self.openai_max_tokens = int(self.openai_max_tokens)
        if isinstance(self.app_port, str):
            self.app_port = int(self.app_port)
        if isinstance(self.cache_size, str):
            self.cache_size = int(self.cache_size)


# 全局配置单例
_config_instance: Optional[Config] = None


def _get_env(key: str, default: Any = None) -> Any:
    """
    从环境变量读取值

    Args:
        key: 环境变量名
        default: 默认值

    Returns:
        环境变量值或默认值
    """
    return os.environ.get(key, default)


def _load_env_file(env_path: Optional[Path] = None) -> None:
    """
    加载 .env 文件

    Args:
        env_path: .env 文件路径，默认从项目根目录加载
    """
    if not DOTENV_AVAILABLE:
        return

    if env_path is None:
        # 从当前文件向上查找 .env 文件
        current_file = Path(__file__).resolve()
        # src/config.py -> project_root/.env
        env_path = current_file.parent.parent / ".env"

    if env_path.exists():
        load_dotenv(env_path)


def _get_config_from_env() -> Config:
    """
    从环境变量构建配置对象

    Returns:
        Config 配置对象
    """
    return Config(
        # OpenAI API 配置
        openai_api_key=_get_env("OPENAI_API_KEY", ""),
        openai_model_name=_get_env("OPENAI_MODEL_NAME", "gpt-4"),
        openai_temperature=float(_get_env("OPENAI_TEMPERATURE", "0.7")),
        openai_max_tokens=int(_get_env("OPENAI_MAX_TOKENS", "2000")),
        openai_base_url=_get_env("OPENAI_BASE_URL") or None,

        # 应用设置
        app_host=_get_env("APP_HOST", "0.0.0.0"),
        app_port=int(_get_env("APP_PORT", "8000")),
        debug=_get_env("DEBUG", "false").lower() in ('true', '1', 'yes', 'on'),

        # 缓存设置
        cache_size=int(_get_env("CACHE_SIZE", "100")),

        # 日志设置
        log_level=_get_env("LOG_LEVEL", "INFO"),
        log_format=_get_env("LOG_FORMAT", "%(asctime)s - %(name)s - %(levelname)s - %(message)s"),
    )


def validate_config(config: Config) -> tuple[bool, list[str]]:
    """
    验证配置有效性

    Args:
        config: 配置对象

    Returns:
        (是否有效, 错误信息列表)
    """
    errors = []

    # 验证 OpenAI API Key
    if not config.openai_api_key:
        errors.append("OPENAI_API_KEY 未设置或为空")

    # 验证模型名称
    if not config.openai_model_name:
        errors.append("OPENAI_MODEL_NAME 未设置或为空")
    elif not isinstance(config.openai_model_name, str):
        errors.append("OPENAI_MODEL_NAME 必须是字符串")

    # 验证温度参数
    if not (0 <= config.openai_temperature <= 2):
        errors.append("OPENAI_TEMPERATURE 必须在 0-2 之间")

    # 验证最大 Token 数
    if config.openai_max_tokens <= 0:
        errors.append("OPENAI_MAX_TOKENS 必须大于 0")

    # 验证端口号
    if not (1 <= config.app_port <= 65535):
        errors.append("APP_PORT 必须在 1-65535 之间")

    # 验证缓存大小
    if config.cache_size < 0:
        errors.append("CACHE_SIZE 必须大于等于 0")

    # 验证日志级别
    valid_log_levels = ['DEBUG', 'INFO', 'WARNING', 'ERROR', 'CRITICAL']
    if config.log_level not in valid_log_levels:
        errors.append(f"LOG_LEVEL 必须是 {valid_log_levels} 之一")

    return len(errors) == 0, errors


def load_config(env_path: Optional[Path] = None, validate: bool = True) -> Config:
    """
    加载配置

    Args:
        env_path: .env 文件路径
        validate: 是否验证配置有效性

    Returns:
        Config 配置对象

    Raises:
        ValueError: 当 validate=True 且配置无效时抛出
    """
    # 先加载 .env 文件
    _load_env_file(env_path)

    # 从环境变量构建配置
    config = _get_config_from_env()

    # 验证配置
    if validate:
        is_valid, errors = validate_config(config)
        if not is_valid:
            raise ValueError(f"配置无效: {', '.join(errors)}")

    return config


def get_config(reload: bool = False) -> Config:
    """
    获取配置单例

    Args:
        reload: 是否强制重新加载

    Returns:
        Config 配置对象
    """
    global _config_instance

    if _config_instance is None or reload:
        _config_instance = load_config()

    return _config_instance


def reset_config() -> None:
    """重置配置单例（主要用于测试）"""
    global _config_instance
    _config_instance = None


@dataclass
class APIConfig:
    """API 配置（用于传递给各个模块）"""
    api_key: str = ""
    model_name: str = "gpt-4"
    temperature: float = 0.7
    max_tokens: int = 2000
    base_url: Optional[str] = None
    use_mock: bool = False

    @classmethod
    def from_config(cls, config: Config) -> "APIConfig":
        """
        从全局 Config 创建 APIConfig

        Args:
            config: 全局配置对象

        Returns:
            APIConfig 实例
        """
        return cls(
            api_key=config.openai_api_key,
            model_name=config.openai_model_name,
            temperature=config.openai_temperature,
            max_tokens=config.openai_max_tokens,
            base_url=config.openai_base_url,
            use_mock=not bool(config.openai_api_key),  # 无 API key 时使用 mock
        )


def get_api_config() -> APIConfig:
    """
    获取 API 配置（便捷函数）

    Returns:
        APIConfig 实例
    """
    config = get_config()
    return APIConfig.from_config(config)


# 便捷函数：检查是否使用 mock 模式
def is_mock_mode() -> bool:
    """检查是否使用 mock 模式（无 API key 时）"""
    config = get_config()
    return not bool(config.openai_api_key)
