"""全局配置：从 server/.env 或系统环境变量读取。

命名规则：这里的字段用小写（如 deepseek_api_key），
对应的环境变量用大写（DEEPSEEK_API_KEY），pydantic-settings 会自动匹配。
"""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

# server/ 目录的绝对路径。用绝对路径找 .env，这样无论从哪个目录启动都能读到。
SERVER_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    """应用配置。所有值都能在 .env 中覆盖。"""

    model_config = SettingsConfigDict(
        env_file=SERVER_DIR / ".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # ---------- 应用 ----------
    app_name: str = "SQLGen 电力营销问答式 SQL 生成系统"
    app_version: str = "0.1.0"
    # 前端开发地址，多个用英文逗号分隔
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    # 敏感信息加密密钥（数据源密码用 Fernet 加密后入库）。
    # 默认值只适合本地开发；正式使用请改成随机长字符串，且不要提交到仓库。
    app_secret_key: str = "sqlgen-dev-secret-change-me"

    # ---------- 平台库（sqlgen，读写） ----------
    db_platform_url: str = (
        "mysql+pymysql://sqlgen_app:sqlgen_app_2026@127.0.0.1:3306/sqlgen?charset=utf8mb4"
    )

    # ---------- 业务库（demo_marketing，只读） ----------
    db_ro_url: str = (
        "mysql+pymysql://sqlgen_ro:sqlgen_ro_2026@127.0.0.1:3306/demo_marketing?charset=utf8mb4"
    )
    # 试跑 SQL 的读超时（秒）
    db_ro_read_timeout: int = 10

    # ---------- 本地结构库（写连接） ----------
    # 仅用于「导入表结构」（单表 DDL 建表），不用于业务查询。
    # 导入时要求数据源 db_schema 与这里的库名一致，防止误写生产库。
    db_struct_url: str = (
        "mysql+pymysql://root:root123@127.0.0.1:3306/epmp_mock?charset=utf8mb4"
    )

    # ---------- 大模型（DeepSeek） ----------
    # 为空表示未配置：系统仍可启动，但生成功能不可用
    deepseek_api_key: str = ""
    llm_base_url: str = "https://api.deepseek.com"
    llm_model: str = "deepseek-chat"
    llm_timeout_seconds: int = 60
    llm_max_retries: int = 2
    # 单次生成最大输出 tokens。V4.1 Flash 最大支持 384K，太小会导致 JSON 被截断
    llm_max_output_tokens: int = 8192
    # 成本估算单价（元 / 百万 tokens），只用于统计展示
    llm_input_price_per_million: float = 2.0
    llm_output_price_per_million: float = 8.0

    # ---------- 首次建库时写入 t_app_config 的默认值 ----------
    exec_verify_mode: str = "AUTO"
    daily_token_budget: int = 2_000_000

    # ---------- 功能开关 ----------
    # 案例驱动生成：请求列命中案例时，用命中案例的引用列闭包裁剪表结构；
    # false 时完全回退旧逻辑（example_service.search + 原 schema 注入）
    example_driven_schema: bool = True
    # O1：单个字段枚举超过该值不整段展开（改为按问题命中筛选 + m_p_code 提示）
    max_inline_enum_items: int = 20
    # O6：案例驱动模式下存在缺失列时，通用整表兜底上限（无缺失列时强制为 0）
    example_fallback_table_limit: int = 2
    # O7：是否注入 EPMP 表 JOIN 关系图谱与 1 跳桥接表
    join_graph_enabled: bool = True
    # O9：后置语义守卫（漏列/漏 org_no/反模式升级）
    semantic_guard_enabled: bool = True
    # O11-A：条件两阶段生成（核心表 >20 且 missing>=2 或列清单未命中案例时先 PLAN_TABLES）
    two_stage_on_missing: bool = True
    # 多轮追问自动改写（仅在会话历史非空时触发，首轮零开销）
    enable_query_rewrite: bool = True

    # ---------- 鉴权 ----------
    # 普通用户 token 12 小时；管理员 token 10 小时（后台管理逐条审核/录入很费时，
    # 1 小时会被反复踢回登录页，用户反馈后改成 10 小时）
    user_token_ttl_hours: int = 12
    admin_token_ttl_hours: int = 10

    @property
    def llm_configured(self) -> bool:
        """是否配置了 API Key（前端据此提示"未配置大模型"）。"""
        return bool(self.deepseek_api_key.strip())

    @property
    def llm_chat_url(self) -> str:
        """完整的对话接口地址，兼容 OpenAI 风格的 base_url。"""
        return self.llm_base_url.rstrip("/") + "/chat/completions"

    @property
    def cors_origin_list(self) -> list[str]:
        """把逗号分隔的跨域地址转成列表。"""
        return [item.strip() for item in self.cors_origins.split(",") if item.strip()]


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """只读取一次配置；测试时可以调用 get_settings.cache_clear() 重置。"""
    return Settings()


settings = get_settings()
