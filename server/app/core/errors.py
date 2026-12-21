"""业务异常定义。

统一响应体约定（docs/04 §1.1）：
    {"code": 0, "msg": "ok", "data": ...}

code 与 HTTP 状态码的对应关系：
    400 / 429 / 500 -> HTTP 200（前端读 code 判断）
    401 / 403       -> HTTP 401 / 403（前端拦截器据此跳登录页）
"""


class BizError(Exception):
    """业务异常：抛出后由全局异常处理器转成统一响应体。"""

    def __init__(self, msg: str, code: int = 400, http_status: int | None = None):
        super().__init__(msg)
        self.msg = msg
        self.code = code
        # 不传时按契约表自动推导
        self.http_status = http_status if http_status is not None else _default_http_status(code)


def _default_http_status(code: int) -> int:
    """按接口契约把业务码映射成 HTTP 状态码。"""
    if code in (401, 403):
        return code
    return 200


class UnauthorizedError(BizError):
    """未登录或 token 失效。"""

    def __init__(self, msg: str = "未登录或登录已过期，请重新登录"):
        super().__init__(msg, code=401)


class ForbiddenError(BizError):
    """没有管理员权限。"""

    def __init__(self, msg: str = "无管理员权限"):
        super().__init__(msg, code=403)


class BudgetExceededError(BizError):
    """当日 token 预算已用完。"""

    def __init__(self, used: int, budget: int):
        msg = f"今日大模型额度已用完（{used}/{budget}），请联系管理员或明日再试"
        super().__init__(msg, code=429)
