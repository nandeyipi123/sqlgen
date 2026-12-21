"""种子数据：系统配置 + 5 段提示词模板。

- 密码用 bcrypt 在迁移执行时现算哈希（不把哈希值写死，避免版本差异）
- 提示词内容读取 seed/prompt-v1.json（只读，不修改该文件）

Revision ID: 0002_seed
Revises: 0001_init
Create Date: 2026-11-12
"""

import json
from pathlib import Path

import bcrypt
import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision = "0002_seed"
down_revision = "0001_init"
branch_labels = None
depends_on = None

# server/alembic/versions/0002_seed.py -> 上三级是项目根目录
PROJECT_ROOT = Path(__file__).resolve().parents[3]
PROMPT_SEED_FILE = PROJECT_ROOT / "seed" / "prompt-v1.json"

# 提示词 code -> 中文说明（只用于 t_prompt_template.remark）
PROMPT_REMARKS = {
    "GENERATE": "主生成提示词",
    "REPAIR": "校验/执行失败后的修复提示词",
    "COLUMN_NAMING": "AI 补字段中文名",
    "ENUM_LABELING": "AI 标注枚举值含义",
    "EXAMPLE_DESCRIBE": "给导入 SQL 生成问题描述",
}

# 会被写入 / 删除的配置键
CONFIG_KEYS = (
    "login_password",
    "admin_password",
    "exec_verify_mode",
    "daily_token_budget",
    "llm_model",
    "llm_base_url",
    "app_title",
)

# 登录 / 管理员密码（甲方在 docs 中约定的初始值）
INITIAL_LOGIN_PASSWORD = "sqlgen@2026"
INITIAL_ADMIN_PASSWORD = "admin@2026"


def _bcrypt_hash(plain: str) -> str:
    """现算 bcrypt 哈希。"""
    return bcrypt.hashpw(plain.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def upgrade() -> None:
    """写入配置项与提示词模板。"""
    config_rows = [
        {
            "config_key": "login_password",
            "config_value": _bcrypt_hash(INITIAL_LOGIN_PASSWORD),
            "remark": "登录密码（bcrypt 哈希，初始值 sqlgen@2026）",
        },
        {
            "config_key": "admin_password",
            "config_value": _bcrypt_hash(INITIAL_ADMIN_PASSWORD),
            "remark": "管理员密码（bcrypt 哈希，初始值 admin@2026）",
        },
        {
            "config_key": "exec_verify_mode",
            "config_value": "AUTO",
            "remark": "试跑档位 AUTO/MANUAL/OFF",
        },
        {
            "config_key": "daily_token_budget",
            "config_value": "2000000",
            "remark": "每日 token 预算",
        },
        {
            "config_key": "llm_model",
            "config_value": "deepseek-chat",
            "remark": "大模型名称",
        },
        {
            "config_key": "llm_base_url",
            "config_value": "https://api.deepseek.com",
            "remark": "大模型接口地址（OpenAI 兼容）",
        },
        {
            "config_key": "app_title",
            "config_value": "电力营销 SQL 助手",
            "remark": "系统显示名称",
        },
    ]
    config_table = sa.table(
        "t_app_config",
        sa.column("config_key", sa.String),
        sa.column("config_value", sa.String),
        sa.column("remark", sa.String),
    )
    op.bulk_insert(config_table, config_rows)

    if not PROMPT_SEED_FILE.exists():
        raise RuntimeError(f"找不到提示词种子文件：{PROMPT_SEED_FILE}")
    seed_data = json.loads(PROMPT_SEED_FILE.read_text(encoding="utf-8"))
    prompt_rows = [
        {
            "code": item["code"],
            "content": item["content"],
            "remark": PROMPT_REMARKS.get(item["code"], item["code"]),
        }
        for item in seed_data.get("prompts", [])
    ]
    prompt_table = sa.table(
        "t_prompt_template",
        sa.column("code", sa.String),
        sa.column("content", sa.String),
        sa.column("remark", sa.String),
    )
    op.bulk_insert(prompt_table, prompt_rows)


def downgrade() -> None:
    """删除本迁移写入的种子数据。"""
    codes = ", ".join(f"'{code}'" for code in PROMPT_REMARKS)
    keys = ", ".join(f"'{key}'" for key in CONFIG_KEYS)
    op.execute(f"DELETE FROM t_prompt_template WHERE code IN ({codes})")
    op.execute(f"DELETE FROM t_app_config WHERE config_key IN ({keys})")
