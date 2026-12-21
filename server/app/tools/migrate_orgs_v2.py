"""组织字典清洗与导入（M5）：用「爬取的组织树 + 生产 ac_org 导出」重建 t_org_dict。

背景（为什么要有这个工具）：
- 旧字典是 ac_org 的**原样全量导入**（831 条），里面混了 500+ 条部门/班组/变电站/测试数据。
  这些噪声会被 `schema_context.recall_orgs` 召回并注入 prompt，占用 40 行组织段配额，
  还会让模型把"公司领导""市场营销部"当成可以按 org_no 过滤的单位。
- 用户重新爬取了一份「单位级」组织树（`import/epmp/org-tree-v2.json`，68 个节点）。
- 但业务库 `epmp` 里 `org_no` 存的是 **ac_org.id**，新爬取的树里有 26 个节点的编码在生产
  ac_org 里不存在（新组织架构未同步），直接照搬会导致"按单位过滤查不到数"。
  因此默认策略：
    1) 以生产 ac_org 为骨架（编码权威），删掉部门/班组/变电站/测试等噪声；
    2) 用新爬取的树**修正能对上编码的单位的名称与层级**（编码冲突的两处不覆盖，见 CONFLICT）；
    3) 保留供电所/供电服务站级（真实 SQL 出现过 `org_no LIKE '510010233%'`，北坝供电所）；
    4) 新树里 ac_org 没有的 26 个单位**不导入**（只进报告，避免生成查不到数的过滤条件）。

用法（在 server/ 目录，默认 dry-run 不写库）：

    # 1) 预览：会保留多少、删多少、覆盖多少名字
    uv run python -m app.tools.migrate_orgs_v2

    # 2) 真正写库（先自动备份旧数据到 import/epmp/org-backup-*.json + seed/epmp/org-backup-*.sql）
    uv run python -m app.tools.migrate_orgs_v2 --apply

    # 3) 如果你确认要「完全照搬爬取的 68 条」（编码与生产不一致的风险自负）
    uv run python -m app.tools.migrate_orgs_v2 --strict-json --apply

    # 4) 不要供电所/供电服务站（只保留公司级）
    uv run python -m app.tools.migrate_orgs_v2 --no-supply-stations --apply
"""

import argparse
import json
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path

from sqlalchemy import delete, select

from app.core.db import PlatformSession
from app.models import OrgDict
from app.services.schema_context import schema_context

ROOT = Path(__file__).resolve().parents[3]
IMPORT_DIR = ROOT / "import" / "epmp"
SEED_DIR = ROOT / "seed" / "epmp"
TREE_FILE = IMPORT_DIR / "org-tree-v2.json"
AC_ORG_FILE = IMPORT_DIR / "raw" / "ac_org.json"

# 这两个编码在新旧系统里指的是不同单位（旧=工程建设本部/筠连分公司，新=宜宾发电/工程建设本部），
# 覆盖名称会把单位搞错，因此保留生产 ac_org 的名称并在报告里列出来。
CONFLICT_IDS = {"5100411", "5100415"}

# 明确不是"用电单位"的节点（部门/班组/设施/测试数据）
DROP_NAME_EXACT = {"客户服务中心", "测试"}
DROP_NAME_ENDS = ("部", "室", "科", "组", "办", "点", "班组")
DROP_NAME_CONTAINS = ("领导", "虚拟", "变电站")
# 这些后缀即使含上面关键词也算单位
KEEP_NAME_ENDS = (
    "本部", "有限公司", "有限责任公司", "股份有限公司", "集团", "电力公司",
    "供电公司", "供电分公司", "分公司", "供电所", "供电服务站", "供电服务中心",
    "客服中心", "局",
)
# 供电所级（--no-supply-stations 时整体排除）
SUPPLY_NAME_ENDS = ("供电所", "供电分公司", "供电服务站", "供电服务中心")
# type=0 的兜底：排除这些关键词后仍保留（少量历史单位命名不规范，如"城区农电所""达普"）
TYPE0_DROP_KEYWORDS = ("部", "室", "科", "组", "中心", "领导", "虚拟", "变电站", "电站", "厂", "班", "队", "点")


def flatten_tree(nodes, parent_id=None, depth=0, path=None, names=None, out=None):
    """把 children 树摊平，计算 depth / id_path / name_path（以树为准）。"""
    out = out if out is not None else []
    path = path or []
    names = names or []
    for node in nodes:
        org_no = str(node["id"])
        my_path = path + [org_no]
        my_names = names + [node["text"]]
        out.append(
            {
                "org_no": org_no,
                "org_code": str(node.get("orgCode") or ""),
                "org_name": node["text"],
                "parent_no": str(parent_id) if parent_id is not None else None,
                "level": depth,
                "id_path": "/".join(my_path) + "/",
                "name_path": "/".join(my_names) + "/",
                "source": "TREE",
            }
        )
        if node.get("children"):
            flatten_tree(node["children"], org_no, depth + 1, my_path, my_names, out)
    return out


def load_inputs():
    tree = flatten_tree(json.loads(TREE_FILE.read_text(encoding="utf-8")))
    ac_org = json.loads(AC_ORG_FILE.read_text(encoding="utf-8"))
    return tree, {str(row["id"]): row for row in ac_org}, ac_org


def classify(name: str, org_no: str, row_type: str, tree_ids: set[str]) -> str:
    """判断一条 ac_org 记录是「单位」还是「噪声」，返回 KEEP 或 DROP:原因。"""
    name = (name or "").strip()
    if org_no in tree_ids:
        return "KEEP:权威单位"
    if name in DROP_NAME_EXACT or org_no in {"111", "222"}:
        return "DROP:测试数据"
    if any(word in name for word in DROP_NAME_CONTAINS):
        return "DROP:设施/虚拟单位"
    if name.endswith("本部"):
        return "KEEP:公司本部"
    if name.endswith(KEEP_NAME_ENDS):
        return "KEEP:单位"
    if name.endswith("所") and any(word in name for word in ("供电", "农电", "营业")):
        return "KEEP:供电所（命名不规范）"
    if name.endswith(DROP_NAME_ENDS):
        return "DROP:部门/班组"
    if name.endswith(("电站", "电厂", "厂")):
        return "DROP:发电设施"
    # 兜底：ac_org 里 type=0 是"单位"，只要不像部门/设施就保留（历史数据命名不规范）
    if str(row_type) == "0" and not any(word in name for word in TYPE0_DROP_KEYWORDS):
        return "KEEP:type0单位"
    return "DROP:非单位节点"


def chain_depth(org_no: str, raw_by_id: dict) -> tuple[int, list[str]]:
    """沿 ac_org.pid 往上走，返回 (深度, 从根到自己的 id 链)。"""
    chain: list[str] = []
    current = org_no
    seen: set[str] = set()
    while current and current not in seen:
        seen.add(current)
        chain.append(current)
        row = raw_by_id.get(current)
        if row is None:
            break
        current = str(row.get("pid") or "")
    chain.reverse()
    return len(chain) - 1, chain


def normalize_name(name: str) -> str:
    """名称归一化：去空白、全角括号转半角，用于新旧系统按名称对单位。"""
    text = (name or "").strip().replace("（", "(").replace("）", ")")
    return "".join(text.split())


def build_rows(
    tree_rows: list[dict],
    raw_by_id: dict,
    strict_json: bool,
    keep_supply: bool,
    include_tree_only: bool = True,
):
    """构造最终要写入 t_org_dict 的行（含 enabled 标记）。"""
    tree_by_id = {row["org_no"]: row for row in tree_rows}
    tree_ids = set(tree_by_id)

    if strict_json:
        # 完全照搬爬取树（编码可能与生产数据不一致，风险自负）
        rows = []
        for row in tree_rows:
            rows.append(
                {
                    "org_no": row["org_no"],
                    "org_name": row["org_name"],
                    "short_name": None,
                    "level": row["level"],
                    "parent_no": row["parent_no"],
                    "id_path": row["id_path"],
                    "name_path": row["name_path"],
                    "enabled": 1,
                }
            )
        return rows, {
            "skipped_tree_only": [],
            "dropped": {},
            "kept": len(rows),
            "name_matched": [],
            "disabled": [],
        }

    kept: dict[str, dict] = {}
    dropped: dict[str, list[str]] = {}
    for org_no, raw in raw_by_id.items():
        verdict = classify(raw.get("name"), org_no, str(raw.get("type")), tree_ids)
        if verdict.startswith("DROP"):
            dropped.setdefault(verdict.split(":")[1], []).append(f"{org_no} {raw.get('name')}")
            continue
        if not keep_supply and any((raw.get("name") or "").endswith(s) for s in SUPPLY_NAME_ENDS):
            dropped.setdefault("供电所（按要求排除）", []).append(f"{org_no} {raw.get('name')}")
            continue
        name = raw.get("name") or ""
        if org_no in tree_by_id and org_no not in CONFLICT_IDS:
            name = tree_by_id[org_no]["org_name"]  # 用新爬取的树修正名称
        kept[org_no] = {
            "org_no": org_no,
            "org_name": name,
            "short_name": (raw.get("short_name") or "").strip() or None,
            "level": None,
            "parent_no": None,
            "id_path": None,
            "name_path": None,
            "enabled": 1,
        }

    # 父节点：沿 pid 找到最近的、保留下来的祖先；同时算层级与路径
    for org_no, row in kept.items():
        _depth, chain = chain_depth(org_no, raw_by_id)
        kept_chain = [item for item in chain if item in kept]
        row["level"] = len(kept_chain) - 1
        row["parent_no"] = kept_chain[-2] if len(kept_chain) >= 2 else None
        row["id_path"] = "/".join(kept_chain) + "/"
        row["name_path"] = "/".join(kept[item]["org_name"] for item in kept_chain) + "/"

    # 新树里有、但 ac_org 没有的节点：先按「名称完全一致」尝试对上（编码不同的同一单位）
    by_norm_name: dict[str, list[str]] = {}
    for org_no, row in kept.items():
        by_norm_name.setdefault(normalize_name(row["org_name"]), []).append(org_no)
    name_matched: list[tuple[str, str]] = []
    tree_only = []
    for row in tree_rows:
        if row["org_no"] in raw_by_id:
            continue
        candidates = by_norm_name.get(normalize_name(row["org_name"]), [])
        candidates = [item for item in candidates if item not in CONFLICT_IDS]
        if len(candidates) == 1:
            name_matched.append((row["org_no"], candidates[0]))
        else:
            tree_only.append(row)

    # 仍对不上的：作为「禁用」行导入（可见但不注入 prompt，等确认编码后再启用）
    disabled: list[dict] = []
    if include_tree_only:
        for row in tree_only:
            disabled.append(
                {
                    "org_no": row["org_no"],
                    "org_name": row["org_name"],
                    "short_name": None,
                    "level": row["level"],
                    "parent_no": row["parent_no"],
                    "id_path": row["id_path"],
                    "name_path": row["name_path"],
                    "enabled": 0,
                }
            )

    rows = sorted(kept.values(), key=lambda item: (item["level"], item["org_no"]))
    rows += sorted(disabled, key=lambda item: (item["level"] or 0, item["org_no"]))
    return rows, {
        "skipped_tree_only": tree_only,
        "dropped": dropped,
        "kept": len(kept),
        "name_matched": name_matched,
        "disabled": disabled,
    }


def validate(rows: list[dict]) -> list[str]:
    """入库前自检，返回问题列表（为空才允许 apply）。"""
    problems: list[str] = []
    seen: set[str] = set()
    by_no = {row["org_no"]: row for row in rows}
    for row in rows:
        if row["org_no"] in seen:
            problems.append(f"org_no 重复：{row['org_no']}")
        seen.add(row["org_no"])
        if not row["org_name"]:
            problems.append(f"{row['org_no']} 名称为空")
        if row["parent_no"] and row["parent_no"] not in by_no:
            problems.append(f"{row['org_no']} 的上级 {row['parent_no']} 不在字典里")
        if row["level"] is None or row["level"] < 0:
            problems.append(f"{row['org_no']} 层级异常：{row['level']}")
        if row["parent_no"] and row["parent_no"] in by_no:
            if by_no[row["parent_no"]]["level"] != row["level"] - 1:
                problems.append(
                    f"{row['org_no']} 层级 {row['level']} 与上级 {row['parent_no']} 的层级不连续"
                )
    # 启用行不能被禁用的行"带出来"：禁用的上级不应有启用的下级（会出现"孤儿单位"）
    for row in rows:
        if row["enabled"] == 1 and row["parent_no"]:
            parent = by_no.get(row["parent_no"])
            if parent is not None and parent["enabled"] == 0:
                problems.append(
                    f"{row['org_no']} 启用但上级 {parent['org_no']} 被禁用（应一起启用或一起禁用）"
                )
    return problems


def write_sql(rows: list[dict], path: Path, ds_id: int) -> None:
    """生成可审阅的导入 SQL（幂等：先删该库再插）。"""
    lines = [
        "-- 组织字典导入（由 app/tools/migrate_orgs_v2.py 生成）",
        f"-- 生成时间：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}；知识库 ds_id={ds_id}；共 {len(rows)} 条",
        f"DELETE FROM t_org_dict WHERE ds_id = {ds_id};",
        "",
    ]
    for row in rows:
        def esc(value):
            if value is None:
                return "NULL"
            return "'" + str(value).replace("\\", "\\\\").replace("'", "''") + "'"

        lines.append(
            "INSERT INTO t_org_dict (ds_id, org_no, org_name, short_name, level, parent_no, id_path, name_path, enabled, sync_at) "
            f"VALUES ({ds_id}, {esc(row['org_no'])}, {esc(row['org_name'])}, {esc(row['short_name'])}, "
            f"{row['level']}, {esc(row['parent_no'])}, {esc(row['id_path'])}, {esc(row['name_path'])}, "
            f"{row.get('enabled', 1)}, NOW());"
        )
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def backup_current(ds_id: int, stamp: str) -> tuple[Path, Path]:
    """备份当前 t_org_dict 数据（JSON + SQL 两份，便于回滚）。"""
    with PlatformSession() as db:
        rows = db.scalars(
            select(OrgDict).where(OrgDict.ds_id == ds_id).order_by(OrgDict.id)
        ).all()
        payload = [
            {
                "org_no": row.org_no,
                "org_name": row.org_name,
                "short_name": row.short_name,
                "level": row.level,
                "parent_no": row.parent_no,
                "id_path": row.id_path,
                "name_path": row.name_path,
                "enabled": row.enabled,
            }
            for row in rows
        ]
    json_path = IMPORT_DIR / f"org-backup-{stamp}.json"
    json_path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8"
    )
    sql_path = SEED_DIR / f"org-backup-{stamp}.sql"
    write_sql([{**row, "short_name": row["short_name"]} for row in payload], sql_path, ds_id)
    return json_path, sql_path


def apply_rows(rows: list[dict], ds_id: int) -> None:
    """事务内：删旧 → 插新。"""
    with PlatformSession() as db:
        db.execute(delete(OrgDict).where(OrgDict.ds_id == ds_id))
        for row in rows:
            db.add(
                OrgDict(
                    ds_id=ds_id,
                    org_no=row["org_no"],
                    org_name=row["org_name"],
                    short_name=row["short_name"],
                    level=row["level"],
                    parent_no=row["parent_no"],
                    id_path=row["id_path"],
                    name_path=row["name_path"],
                    enabled=row.get("enabled", 1),
                )
            )
        db.commit()


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="重建组织字典（默认 dry-run）")
    parser.add_argument("--ds-id", type=int, default=2)
    parser.add_argument("--apply", action="store_true", help="真正写库（默认只预览）")
    parser.add_argument("--strict-json", action="store_true", help="完全照搬爬取树（68 条）")
    parser.add_argument("--no-supply-stations", action="store_true", help="不导入供电所/服务站级")
    parser.add_argument(
        "--no-tree-only",
        action="store_true",
        help="不导入爬取树里 ac_org 没有的节点（默认导入但 enabled=0，不参与 prompt 注入）",
    )
    parser.add_argument("--sql-out", default=str(SEED_DIR / "org-tree-v2-import.sql"))
    parser.add_argument("--report", default=str(IMPORT_DIR / "M5-组织字典清洗.md"))
    args = parser.parse_args()

    tree_rows, raw_by_id, _ = load_inputs()
    rows, info = build_rows(
        tree_rows,
        raw_by_id,
        args.strict_json,
        not args.no_supply_stations,
        include_tree_only=not args.no_tree_only,
    )
    problems = validate(rows)

    enabled_rows = [row for row in rows if row.get("enabled", 1) == 1]
    disabled_rows = [row for row in rows if row.get("enabled", 1) == 0]
    levels = Counter(row["level"] for row in enabled_rows)
    print("=" * 78)
    print(f"知识库 ds_id={args.ds_id}；模式={'照搬爬取树' if args.strict_json else '生产骨架+爬取树改名'}")
    print(f"爬取树节点：{len(tree_rows)}；生产 ac_org：{len(raw_by_id)}")
    print(
        f"最终写入：{len(rows)} 条（启用 {len(enabled_rows)} / 禁用 {len(disabled_rows)}）；"
        f"启用行层级分布：{dict(sorted(levels.items()))}"
    )
    supply = sum(1 for row in enabled_rows if row["org_name"].endswith(SUPPLY_NAME_ENDS))
    print(f"其中供电所/服务站级：{supply} 条")
    print("删除（噪声）统计：" + str({key: len(value) for key, value in info["dropped"].items()}))
    for key, items in info["dropped"].items():
        print(f"  [{key}] 例：{items[:5]}")
    print(f"爬取树里 ac_org 没有的节点：{len(info['skipped_tree_only'])} 个（默认导入为禁用）")
    for row in info["skipped_tree_only"]:
        print(f"  {row['org_no']}  {row['org_name']}")
    if info.get("name_matched"):
        print(f"按名称对上（编码不同、同一单位）：{len(info['name_matched'])} 个")
        for tree_no, ac_no in info["name_matched"]:
            print(f"  爬取树 {tree_no} -> ac_org {ac_no}")
    renamed = [
        row for row in enabled_rows
        if row["org_no"] in {item["org_no"] for item in tree_rows}
        and row["org_no"] in raw_by_id
        and row["org_no"] not in CONFLICT_IDS
        and raw_by_id[row["org_no"]]["name"] != row["org_name"]
    ]
    print(f"用爬取树修正了名称：{len(renamed)} 条")
    for row in renamed:
        print(f"  {row['org_no']}: {raw_by_id[row['org_no']]['name']} -> {row['org_name']}")
    print("=" * 78)
    if problems:
        print(f"自检发现 {len(problems)} 个问题（不允许 apply）：")
        for item in problems[:20]:
            print("  -", item)
        return 1
    print("自检通过：org_no 唯一、上级存在、层级连续")

    if not args.apply:
        print("\n当前是 dry-run，未写库。确认无误后加 --apply 执行。")
        return 0

    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    json_path, sql_path = backup_current(args.ds_id, stamp)
    print(f"已备份旧数据：{json_path.name}（{json_path.stat().st_size} 字节）、{sql_path.name}")
    apply_rows(rows, args.ds_id)
    schema_context.refresh(args.ds_id)
    write_sql(rows, Path(args.sql_out), args.ds_id)

    with PlatformSession() as db:
        count = db.scalar(
            select(OrgDict.id).where(OrgDict.ds_id == args.ds_id).limit(1)
        )
        total = len(db.scalars(select(OrgDict).where(OrgDict.ds_id == args.ds_id)).all())
    print(f"写入完成：t_org_dict ds_id={args.ds_id} 现有 {total} 条；schema_context 已刷新")
    print(f"导入 SQL 已生成：{args.sql_out}")

    # 抽样验证 org_no 与 ac_org 编码一致
    sample = [row for row in rows if row["org_no"] in {"510", "51001", "5100102", "510010233"}]
    for row in sample:
        print(f"  抽样：{row['org_no']} {row['org_name']} lv{row['level']} parent={row['parent_no']}")
    print(f"（首条主键存在性检查：{'OK' if count else '空表！'}）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
