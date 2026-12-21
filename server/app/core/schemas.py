"""接口用的 Pydantic 基类。

接口 JSON 用小驼峰（operatorName / execVerifyMode），
数据库列名用下划线（operator_name / exec_verify_mode），
两边靠 CamelModel 的 alias 自动转换（docs/04 §1.3）。
"""

from pydantic import BaseModel, ConfigDict
from pydantic.alias_generators import to_camel


class CamelModel(BaseModel):
    """接口 JSON 基类：字段自动转成小驼峰。

    例如 Python 里写 operator_name，序列化出去就是 operatorName。
    入参也接受两种写法（小驼峰和下划线都行）。
    """

    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)
