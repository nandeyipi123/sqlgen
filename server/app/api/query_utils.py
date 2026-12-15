"""查询参数容错工具（M5）。

背景：前端/脚本可能传 `?tableName=` 也可能传 `?table_name=`。
如果某一种被静默忽略，调用方会以为在筛 6 行、实际拿到全量 57 行 → 批量操作会误伤数据。

约定（docs/04 §5.7，P0-1）：
- 小驼峰与下划线两种写法都必须生效
- 不认识的参数名：返回 code=400，绝不静默改变查询语义
- 浏览器缓存戳/埋点这类无害参数（`_t` / `t` / `timestamp` / `_`）放行并记 debug 日志
"""

import logging

from fastapi import Request

from app.core.errors import BizError

logger = logging.getLogger("app.api.query")

# 无害的"非过滤"查询参数：放行但不参与查询（前端防缓存/埋点常用）
IGNORED_PARAMS = ("_t", "t", "timestamp", "_")


class QueryFilters:
    """统一读取查询参数，兼容小驼峰/下划线两种写法。"""

    def __init__(
        self,
        request: Request,
        aliases: dict[str, tuple[str, ...]],
        allowed_extra: tuple[str, ...] = (),
    ):
        self._params = request.query_params
        # 规范名 -> 可能出现的写法
        self._aliases = aliases
        allowed = set(allowed_extra)
        for variants in aliases.values():
            allowed.update(variants)

        # 缓存戳/埋点参数：忽略但不报错（debug 级别）
        for key in self._params.keys():
            if key in IGNORED_PARAMS and key not in allowed:
                logger.debug("接口 %s 忽略无害查询参数 %r", request.url.path, key)

        # 其它不认识的参数：直接 400。绝不能"解析失败 → 当没传 → 返回全量"
        unknown = [
            key
            for key in self._params.keys()
            if key not in allowed and key not in IGNORED_PARAMS
        ]
        if unknown:
            logger.warning(
                "接口 %s 收到不支持的查询参数 %s，已拒绝（可用参数：%s）",
                request.url.path,
                unknown,
                ", ".join(sorted(allowed)),
            )
            raise BizError(f"不支持的查询参数：{', '.join(unknown)}")

    def _raw(self, canonical: str) -> str | None:
        for variant in self._aliases.get(canonical, ()):
            if variant in self._params:
                value = self._params.get(variant)
                if value is not None and value.strip() != "":
                    return value
        return None

    def str(self, canonical: str, default: str | None = None) -> str | None:
        value = self._raw(canonical)
        return value if value is not None else default

    def int(self, canonical: str, default: int | None = None) -> int | None:
        value = self._raw(canonical)
        if value is None:
            return default
        try:
            return int(value)
        except ValueError as exc:
            raise BizError(f"参数 {canonical} 必须是整数") from exc

    def bool(self, canonical: str, default: bool = False) -> bool:
        value = self._raw(canonical)
        if value is None:
            return default
        return value.strip().lower() in ("1", "true", "yes", "on")


def ensure_ds_id(ds_id: int | None) -> int:
    """解析知识库 id：不传用默认库；不存在的 dsId → code=400「知识库不存在」。

    M12 所有列表接口统一走这里，保证"绝不返回跨库数据"。
    """
    from app.core.db import PlatformSession
    from app.models import Datasource
    from app.services.schema_context import schema_context

    if ds_id is None:
        ds_id = schema_context.default_ds_id()
    if ds_id is None:
        raise BizError("还没有配置知识库，请先在管理端添加数据源")
    with PlatformSession() as db:
        if db.get(Datasource, ds_id) is None:
            raise BizError("知识库不存在")
    return ds_id
