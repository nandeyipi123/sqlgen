"""M15 前台速查接口 + 管理端代码字典维护 + 提问格式软校验。"""

from sqlalchemy import delete, select

from app.api.chat import _question_format_warnings
from app.core.db import PlatformSession
from app.models import CodeDict


def _user_headers(client, operator="M15前台"):
    response = client.post(
        "/api/auth/login", json={"password": "sqlgen@2026", "operatorName": operator}
    )
    body = response.json()
    assert body["code"] == 0, body
    return {"Authorization": f"Bearer {body['data']['token']}"}


def _admin_headers(client):
    response = client.post("/api/auth/admin-login", json={"password": "admin@2026"})
    body = response.json()
    assert body["code"] == 0, body
    return {"Authorization": f"Bearer {body['data']['adminToken']}"}


def test_enum_search_ds2(client):
    headers = _user_headers(client)
    body = client.get(
        "/api/dict/enums/search?keyword=905&dsId=2", headers=headers
    ).json()
    assert body["code"] == 0, body
    data = body["data"]
    assert data["source"] == "CODE_DICT"
    hit = next(
        item
        for item in data["list"]
        if item["codeValue"] == "905" and item["codeType"] == "elecTypeCode"
    )
    assert hit["codeName"] == "政策性交叉补贴"
    assert hit["fields"], "应能反查到使用该 code_type 的字段"
    assert any(
        field["tableName"] == "m_c_cons" and field["columnName"] == "elec_type_code"
        for field in hit["fields"]
    )
    assert all(
        field["matchedBy"] in ("COLUMN_FIELD", "INFERRED") for field in hit["fields"]
    )
    assert len(hit["fields"]) <= 8


def test_enum_field_ds2(client):
    headers = _user_headers(client)
    body = client.get(
        "/api/dict/enums/field?dsId=2&tableName=m_c_cons&columnName=volt_code",
        headers=headers,
    ).json()
    assert body["code"] == 0, body
    data = body["data"]
    assert data["codeType"] == "psVoltCode"
    assert data["resolvedBy"] in ("COLUMN_FIELD", "INFERRED")
    assert data["businessName"]
    assert data["dataType"]
    values = {item["value"]: item["label"] for item in data["values"]}
    assert "AC00101" in values
    assert data["values"]


def test_enum_field_and_search_ds1(client):
    headers = _user_headers(client)
    field = client.get(
        "/api/dict/enums/field?dsId=1&tableName=c_khxx&columnName=khzt",
        headers=headers,
    ).json()["data"]
    assert field["codeType"] is None
    assert field["resolvedBy"] == "COLUMN_ENUM"
    assert field["hint"] is None
    labels = {item["value"]: item["label"] for item in field["values"]}
    assert labels.get("01") == "正常"

    search = client.get(
        "/api/dict/enums/search?keyword=城东&dsId=1", headers=headers
    ).json()["data"]
    assert search["source"] == "COLUMN_ENUM"
    assert any(item["codeName"] == "城东供电所" for item in search["list"])


def test_enum_types_ds2(client):
    headers = _user_headers(client)
    data = client.get("/api/dict/enums/types?dsId=2", headers=headers).json()["data"]
    assert data["source"] == "CODE_DICT"
    assert len(data["list"]) == 52
    field_counts = [item["fieldCount"] for item in data["list"]]
    assert field_counts == sorted(field_counts, reverse=True)
    for item in data["list"][:5]:
        assert item["valueCount"] >= 1
        assert len(item["sampleValues"]) <= 3
        assert item["sampleValues"][0]["value"] is not None


def test_orgs_public_only_enabled(client):
    headers = _user_headers(client)
    data = client.get("/api/dict/orgs?dsId=2", headers=headers).json()["data"]
    assert data["total"] == 315  # 340 条里启用 315
    assert len(data["list"]) == 20
    assert data["page"] == 1 and data["size"] == 20
    item = data["list"][0]
    assert {"orgNo", "orgName", "shortName", "level", "parentNo", "namePath"} <= set(item)

    only = client.get(
        "/api/dict/orgs?dsId=2&keyword=北坝", headers=headers
    ).json()["data"]
    assert only["total"] == 1
    assert "北坝" in only["list"][0]["orgName"]


def test_default_ds_and_unknown_ds(client):
    headers = _user_headers(client)
    # 不传 dsId → 默认库 ds1
    field = client.get(
        "/api/dict/enums/field?tableName=c_khxx&columnName=khzt", headers=headers
    ).json()["data"]
    assert field["dsId"] == 1
    types = client.get("/api/dict/enums/types", headers=headers).json()["data"]
    assert types["dsId"] == 1 and types["source"] == "COLUMN_ENUM"
    for path in (
        "/api/dict/enums/search?keyword=x&dsId=999",
        "/api/dict/enums/field?dsId=999&tableName=c_khxx&columnName=khzt",
        "/api/dict/enums/types?dsId=999",
        "/api/dict/orgs?dsId=999",
    ):
        body = client.get(path, headers=headers).json()
        assert body["code"] == 400, (path, body)
        assert "知识库不存在" in body["msg"]


def test_token_guards(client):
    admin = _admin_headers(client)
    user = _user_headers(client)
    # 前台接口用 adminToken → 401/403
    front = client.get("/api/dict/enums/types?dsId=1", headers=admin)
    assert front.status_code in (401, 403)
    # 管理端用 userToken → 403
    admin_api = client.put(
        "/api/admin/codes/1", headers=user, json={"codeName": "x"}
    )
    assert admin_api.status_code in (401, 403)


def test_admin_code_update_and_create(client):
    admin = _admin_headers(client)
    listed = client.get("/api/admin/codes?dsId=2&keyword=905&size=5", headers=admin).json()["data"]
    target = next(
        item for item in listed["list"]
        if item["codeType"] == "elecTypeCode" and item["codeValue"] == "905"
    )
    original_name = target["codeName"]
    code_id = target["id"]
    try:
        updated = client.put(
            f"/api/admin/codes/{code_id}",
            headers=admin,
            json={"codeName": "政策性交叉补贴M15"},
        ).json()
        assert updated["code"] == 0, updated
        assert updated["data"]["codeName"] == "政策性交叉补贴M15"
        assert updated["data"]["source"] == "MANUAL"

        rejected = client.put(
            f"/api/admin/codes/{code_id}",
            headers=admin,
            json={"codeValue": "9999"},
        ).json()
        assert rejected["code"] == 400
        assert "不允许修改" in rejected["msg"]
        rejected_type = client.put(
            f"/api/admin/codes/{code_id}",
            headers=admin,
            json={"codeType": "otherType"},
        ).json()
        assert rejected_type["code"] == 400

        created = client.post(
            "/api/admin/codes",
            headers=admin,
            json={
                "dsId": 2,
                "codeType": "M15TestCode",
                "codeValue": "T01",
                "codeName": "M15测试代码",
            },
        ).json()
        assert created["code"] == 0, created
        assert created["data"]["codeType"] == "M15TestCode"
        assert created["data"]["source"] == "MANUAL"

        duplicate = client.post(
            "/api/admin/codes",
            headers=admin,
            json={
                "dsId": 2,
                "codeType": "M15TestCode",
                "codeValue": "T01",
                "codeName": "重复",
            },
        ).json()
        assert duplicate["code"] == 400
        assert "已存在" in duplicate["msg"]
    finally:
        client.put(
            f"/api/admin/codes/{code_id}",
            headers=admin,
            json={"codeName": original_name},
        )
        with PlatformSession() as db:
            db.execute(
                delete(CodeDict).where(
                    CodeDict.ds_id == 2,
                    CodeDict.code_type == "M15TestCode",
                    CodeDict.code_value == "T01",
                )
            )
            db.commit()


def test_question_format_soft_check():
    standard = "组织编号 5100150，统计电费，包括：户号、户名、欠费金额"
    assert _question_format_warnings(standard) == []
    # 标准提问实际常用「包括列：」，不应误报缺列清单
    standard_lie = "请查询组织编号为 5100150 的客户，包括列：户号、户名、欠费金额"
    assert _question_format_warnings(standard_lie) == []

    missing_both = _question_format_warnings("查一下欠费客户")
    assert len(missing_both) == 2
    assert any("组织编号" in item for item in missing_both)
    assert any("列清单" in item for item in missing_both)

    partial = _question_format_warnings("组织编号为 5100150 的欠费")
    assert len(partial) == 1 and "列清单" in partial[0]


# ---------- M16：组织树 ----------
def _walk(nodes, depth=0):
    """遍历树节点（带深度），返回 [(node, depth)]。"""
    result = []
    for node in nodes:
        result.append((node, depth))
        result.extend(_walk(node.get("children") or [], depth + 1))
    return result


def _find(nodes, org_no):
    for node, _ in _walk(nodes):
        if node["orgNo"] == org_no:
            return node
    return None


def test_org_tree_full(client):
    headers = _user_headers(client)
    data = client.get("/api/dict/orgs/tree?dsId=2", headers=headers).json()["data"]
    assert data["dsId"] == 2
    assert data["total"] == 315
    assert data["matched"] == 0
    assert data["truncated"] is False
    assert len(data["roots"]) == 1
    root = data["roots"][0]
    assert root["orgNo"] == "510"
    assert root["level"] == 0
    assert root["childrenCount"] == len(root["children"])

    dazhou = _find(data["roots"], "5100150")
    assert dazhou is not None
    assert dazhou["childrenCount"] == len(dazhou["children"]) == 7
    assert _find(dazhou["children"], "510015001") is not None

    yongan = _find(data["roots"], "5100102")
    assert yongan is not None
    assert _find(yongan["children"], "510010233") is not None

    # 禁用行（5100126 综能）不出现在任何子树
    assert _find(data["roots"], "5100126") is None
    all_nos = {node["orgNo"] for node, _ in _walk(data["roots"])}
    assert "5100126" not in all_nos
    assert len(all_nos) == 315


def test_org_tree_keyword_prune_beibai(client):
    headers = _user_headers(client)
    data = client.get(
        "/api/dict/orgs/tree?dsId=2&keyword=北坝", headers=headers
    ).json()["data"]
    assert data["matched"] >= 1
    assert data["total"] == 315
    # 祖先链完整：510 → 51001 → 5100102 → 510010233，其它分支剪掉
    assert len(data["roots"]) == 1
    root = data["roots"][0]
    assert root["orgNo"] == "510"
    chain = [root]
    while chain[-1]["children"]:
        assert len(chain[-1]["children"]) == 1, "keyword 剪枝后不应保留其它分支"
        chain.append(chain[-1]["children"][0])
    assert [node["orgNo"] for node in chain] == ["510", "51001", "5100102", "510010233"]
    assert chain[-1]["matched"] is True
    assert all(node["matched"] is False for node in chain[:-1])
    assert chain[-1]["childrenCount"] == 0


def test_org_tree_keyword_dazhou_keeps_children(client):
    headers = _user_headers(client)
    data = client.get(
        "/api/dict/orgs/tree?dsId=2&keyword=达州", headers=headers
    ).json()["data"]
    assert data["matched"] >= 1
    node = _find(data["roots"], "5100150")
    assert node is not None and node["matched"] is True
    assert node["childrenCount"] == 7, "命中公司的下级应保留"
    assert _find(node["children"], "510015001") is not None


def test_org_tree_default_and_unknown_ds(client):
    headers = _user_headers(client)
    # 不传 dsId → 默认 ds1（示例库无组织数据 → 空树，不报错）
    demo = client.get("/api/dict/orgs/tree", headers=headers).json()["data"]
    assert demo["dsId"] == 1
    assert demo["total"] == 0
    assert demo["roots"] == []
    assert demo["matched"] == 0

    unknown = client.get("/api/dict/orgs/tree?dsId=999", headers=headers).json()
    assert unknown["code"] == 400 and "知识库不存在" in unknown["msg"]

    bad_param = client.get(
        "/api/dict/orgs/tree?dsId=2&foo=bar", headers=headers
    ).json()
    assert bad_param["code"] == 400
