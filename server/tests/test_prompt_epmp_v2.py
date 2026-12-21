"""O8：EPMP 专属提示词模板 SQL（GENERATE_DS_2 / REPAIR_DS_2）+ apply 脚本 + system_service 放行。"""

import re
from pathlib import Path

import pytest
from sqlalchemy import select

from app.core.db import PlatformSession
from app.core.errors import BizError
from app.models import PromptTemplate
from app.services import system_service
from app.tools import apply_epmp_prompts as apply_script

PROJECT_ROOT = Path(__file__).resolve().parents[2]
SQL_PATH = PROJECT_ROOT / "seed" / "epmp" / "prompt-epmp-v2.sql"
GLOBAL_CODES = {"GENERATE", "REPAIR", "COLUMN_NAMING", "ENUM_LABELING", "EXAMPLE_DESCRIBE"}


@pytest.fixture(scope="module")
def templates() -> list[dict]:
    assert SQL_PATH.exists(), "缺少 seed/epmp/prompt-epmp-v2.sql"
    return apply_script.parse_prompt_sql(SQL_PATH.read_text(encoding="utf-8"))


def test_two_ds_templates_parsed_and_valid(templates):
    assert [item["code"] for item in templates] == ["GENERATE_DS_2", "REPAIR_DS_2"]
    assert apply_script.validate_templates(templates) == []
    assert len(templates[0]["content"]) > 2000
    assert len(templates[1]["content"]) > 600


def test_generate_ds_2_contains_o8_rules(templates):
    content = templates[0]["content"]
    # 占位符（与 prompt_builder 的 _fill 对齐）
    for placeholder in ("{schema}", "{glossary}", "{examples}"):
        assert placeholder in content
    # 规则 11：统一 LEFT JOIN m_p_code（不再示例库 CASE WHEN 枚举）
    assert "m_p_code" in content and "code_type" in content
    assert "LEFT JOIN m_p_code pN" in content
    # 规则 16：JOIN 关系 + 防翻倍（"严禁臆造关联键"；JOIN 段标题里是"禁止臆造关联键"）
    assert "表关联关系" in content
    assert "臆造关联键" in content
    assert "严格遵循" in content
    assert "行翻倍" in content
    assert "m_c_meter_mp_rela" in content
    # 规则 17：缺列透明 NULL AS + assumptions
    assert "NULL AS" in content
    assert "assumptions" in content
    assert "未找到" in content and "NULL 占位" in content
    # 基础约束
    assert "MySQL 5.7" in content and "SELECT *" in content
    assert "org_no LIKE" in content
    assert "ac_org" in content
    # 示例库拼音字段示例必须删除（epmp 专属）
    for demo_token in ("a.khmc", "khmc", "gds", "yhlx", "khzt", "yhzt", "jldlx"):
        assert demo_token not in content, f"GENERATE_DS_2 仍含示例库字段示例：{demo_token}"


def test_repair_ds_2_contains_context_placeholders(templates):
    content = templates[1]["content"]
    for placeholder in (
        "{question}",
        "{lastSql}",
        "{error}",
        "{relevantSchema}",
        "{glossary}",
        "{exampleHint}",
    ):
        assert placeholder in content, f"REPAIR_DS_2 缺占位符 {placeholder}"
    # 修复上下文：口径 / 范例 / JOIN 关系 / 完整字段 / 枚举统一 / 缺列透明
    assert "业务口径" in content and "参考范例" in content
    assert "表关联关系" in content
    assert "m_p_code" in content
    assert "NULL AS" in content
    assert "MySQL 5.7" in content


def test_sql_file_is_safe_and_idempotent():
    raw = SQL_PATH.read_text(encoding="utf-8")
    assert raw.count("INSERT INTO `t_prompt_template`") == 2
    assert raw.count("ON DUPLICATE KEY UPDATE") == 2
    # 只 upsert DS 两行，不删全局模板、不碰其它表
    inserts = re.findall(
        r"INSERT INTO `t_prompt_template`[^;]*?VALUES\s*\(\s*'([^']+)'", raw, flags=re.S
    )
    assert inserts == ["GENERATE_DS_2", "REPAIR_DS_2"]
    for dangerous in ("DELETE FROM", "TRUNCATE", "DROP TABLE", "ALTER TABLE", "UPDATE `t_prompt_template` SET"):
        assert dangerous not in raw
    assert "START TRANSACTION" in raw and "COMMIT" in raw


def test_validate_rejects_global_code_and_missing_placeholders():
    # 只允许 *_DS_<n> 形式，防误改全局 5 段模板
    problems = apply_script.validate_templates(
        [{"code": "GENERATE", "content": "{schema}{glossary}{examples}", "remark": ""}]
    )
    assert any("只允许" in item for item in problems)
    # 缺必需占位符
    problems2 = apply_script.validate_templates(
        [{"code": "GENERATE_DS_9", "content": "没有占位符", "remark": ""}]
    )
    assert any("{schema}" in item for item in problems2)
    problems3 = apply_script.validate_templates(
        [{"code": "REPAIR_DS_9", "content": "{question} {lastSql} {error}", "remark": ""}]
    )
    assert any("{relevantSchema}" in item for item in problems3)
    # 空模板集
    assert apply_script.validate_templates([])


def test_parse_prompt_sql_extracts_upsert_rows():
    sql = (
        "INSERT INTO `t_prompt_template` (`code`, `content`, `remark`) VALUES "
        "('GENERATE_DS_9', '你好 ''x''，DATE_FORMAT(x, ''%Y-%m-%d'')', 'remark9') "
        "ON DUPLICATE KEY UPDATE `content` = VALUES(`content`), `remark` = VALUES(`remark`);"
    )
    records = apply_script.parse_prompt_sql(sql)
    assert records == [
        {
            "code": "GENERATE_DS_9",
            "content": "你好 'x'，DATE_FORMAT(x, '%Y-%m-%d')",
            "remark": "remark9",
        }
    ]
    # 非 INSERT / 缺列 / 空内容 → 不产出记录（不抛异常，由 validate_templates 报"没有模板"）
    assert apply_script.parse_prompt_sql("this is not sql") == []
    assert apply_script.parse_prompt_sql("SELECT 1") == []
    assert (
        apply_script.parse_prompt_sql(
            "INSERT INTO `t_prompt_template` (`code`, `content`, `remark`) VALUES ('GENERATE_DS_9', '', 'r');"
        )
        == []
    )


def test_dry_run_does_not_write_prompt_table(templates, capsys):
    """dry-run 只打印 code/长度/diff 摘要，不改 t_prompt_template。"""

    def snapshot() -> dict[str, tuple[str, str]]:
        with PlatformSession() as db:
            return {
                row.code: (row.content or "", row.remark or "")
                for row in db.scalars(select(PromptTemplate)).all()
            }

    before = snapshot()
    rc = apply_script.main(["--file", str(SQL_PATH)])
    output = capsys.readouterr().out
    assert rc == 0
    assert "dry-run" in output
    assert "GENERATE_DS_2" in output and "REPAIR_DS_2" in output
    assert snapshot() == before, "dry-run 不允许写 t_prompt_template"


def test_system_service_allows_ds_prompt_codes():
    for code in (*GLOBAL_CODES, "GENERATE_DS_2", "REPAIR_DS_12"):
        assert system_service.is_prompt_code_allowed(code) is True
    for code in (
        "GENERATE_DS_",
        "GENERATE_DS_x",
        "FOO_DS_2",
        "generate_ds_2",
        "GENERATE_DS_2_X",
        "GENERATE_DS",
        "",
    ):
        assert system_service.is_prompt_code_allowed(code) is False

    # 不允许的 code：仍是原错误文案
    with pytest.raises(BizError) as exc:
        system_service.update_prompt("BAD_CODE", "x")
    assert "只能修改" in str(exc.value)
    # 放行 GENERATE_DS_99（未写库：库里不存在 → 提示不存在）
    with pytest.raises(BizError) as exc2:
        system_service.update_prompt("GENERATE_DS_99", "x")
    assert "不存在" in str(exc2.value)


def test_list_prompts_includes_global_and_allowed_ds_codes():
    items = system_service.list_prompts()
    codes = {item["code"] for item in items}
    assert GLOBAL_CODES <= codes
    assert all(system_service.is_prompt_code_allowed(code) for code in codes)
    # 若 Lead 已 apply，则应能看到 DS 两行（未 apply 也不报错）
    for code in ("GENERATE_DS_2", "REPAIR_DS_2"):
        if code in codes:
            row = next(item for item in items if item["code"] == code)
            assert len(row["content"]) > 100
