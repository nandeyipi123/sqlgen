"""文本处理小工具：token 粗估、中文 2-gram、关键词包含判断。

token 估算用 len(text)//2（docs/02 §4.1 的粗估方式），中文场景够用且不依赖分词库。
"""

import re


def estimate_tokens(text: str) -> int:
    """粗估 token 数：中文约 1 字 ≈ 0.5 token。"""
    return len(text) // 2


def clean_text(text: str) -> str:
    """只保留中文、字母、数字，去掉标点和空白。"""
    return re.sub(r"[^\w\u4e00-\u9fff]+", "", (text or "").lower())


def bigrams(text: str) -> set[str]:
    """把中文文本切成 2-gram 集合，用于粗糙的关键词重合度计算。

    例："城东供电所" -> {"城东", "东供", "供电", "电所"}
    """
    cleaned = clean_text(text)
    if len(cleaned) < 2:
        return {cleaned} if cleaned else set()
    return {cleaned[i : i + 2] for i in range(len(cleaned) - 1)}


def keyword_overlap(question: str, target: str) -> int:
    """两个文本的 2-gram 重合个数（用于范例/表召回打分）。"""
    return len(bigrams(question) & bigrams(target))
