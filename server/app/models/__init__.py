"""ORM 模型合集：导入本包即可拿到全部表。

表清单见 docs/08-数据库DDL.sql（唯一事实来源）；M7 新增 t_code_dict（见 docs/17）。
"""

from app.models.chat import ChatMessage, ChatSession, SqlReview
from app.models.knowledge import (
    CodeDict,
    ColumnDict,
    ColumnEnum,
    Glossary,
    OrgDict,
    SqlExample,
    TableDict,
)
from app.models.system import AppConfig, Datasource, LlmCallLog, PromptTemplate

__all__ = [
    "AppConfig",
    "Datasource",
    "TableDict",
    "ColumnDict",
    "ColumnEnum",
    "CodeDict",
    "OrgDict",
    "Glossary",
    "SqlExample",
    "ChatSession",
    "ChatMessage",
    "SqlReview",
    "LlmCallLog",
    "PromptTemplate",
]
