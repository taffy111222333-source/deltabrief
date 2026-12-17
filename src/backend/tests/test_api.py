import json

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.config import settings
from app.database import Base, get_db
from app.main import app
from app.models import ChangeItem, ParseJob, Patch
from app.services.auditor import audit_parse_result, extract_key_tokens
from app.services.exporter import build_public_snapshot, export_public_snapshot
from app.services.fetcher import (
    FetchError,
    bbcode_to_markdown,
    fetch_official_announcement,
    parse_steam_event_html,
)
from app.services.parser import LLMCallResult, parse_patch_with_llm, split_announcement
from app.services.segmenter import segment_announcement
from seed import (
    PATCH_S12_LAUNCH_ID,
    PATCH_S12_MID_ID,
    PATCH_UPCOMING_DRAFT_ID,
    SEED_ITEMS,
    SEED_PATCHES,
)

ADMIN_HEADERS = {"X-Admin-Token": "test-secret-token"}


@pytest.fixture()
def db_session(monkeypatch):
    monkeypatch.setattr(settings, "admin_token", "test-secret-token")
    monkeypatch.setattr(settings, "llm_api_key", "")
    monkeypatch.setattr(settings, "llm_model", "deepseek-flash")

    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        future=True,
    )

    @event.listens_for(engine, "connect")
    def _fk_on(dbapi_conn, _rec):
        cur = dbapi_conn.cursor()
        cur.execute("PRAGMA foreign_keys=ON")
        cur.close()

    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)

    session = TestingSessionLocal()
    try:
        for p in SEED_PATCHES:
            session.add(Patch(**p))
        session.flush()
        for it in SEED_ITEMS:
            session.add(ChangeItem(**it))
        session.commit()
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)


@pytest.fixture()
def client(db_session):
    def _override_get_db():
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


def test_health(client: TestClient):
    res = client.get("/api/health")
    assert res.status_code == 200
    assert res.json()["status"] == "ok"


def test_public_patches_focus_on_s12_and_use_direct_urls(client: TestClient):
    res = client.get("/api/patches")
    assert res.status_code == 200
    data = res.json()
    ids = [p["id"] for p in data]
    assert ids == [PATCH_S12_MID_ID, PATCH_S12_LAUNCH_ID]
    assert PATCH_UPCOMING_DRAFT_ID not in ids

    for p in data:
        assert p["release_stage"] == "current"
        assert p["season_code"] == "S12"
        # 不得退化为官网首页
        assert p["source_url"] and p["source_url"].rstrip("/") != "https://df.qq.com"

    # 12-10 季中：17 条种子中 1 条暖冬节隐藏，公开计数 16
    assert data[0]["counts"]["total"] == 16
    # 11-05 赛季开启：11 条种子（含 5 种新弹药）中 1 条联动活动隐藏，公开计数 10
    assert data[1]["counts"]["total"] == 10

    # 尚未发布 upcoming 公告
    up = client.get("/api/patches", params={"release_stage": "upcoming"}).json()
    assert up == []
    assert client.get(f"/api/patches/{PATCH_UPCOMING_DRAFT_ID}").status_code == 404


def test_release_stage_and_include_archive_filtering(client: TestClient):
    # 添加一条 archive 历史公告，验证首页 include_archive=false 不会拉到它
    created = client.post(
        "/api/admin/patches",
        headers=ADMIN_HEADERS,
        json={
            "title": "旧赛季归档公告",
            "patch_date": "2026-06-01",
            "patch_type": "season",
            "release_stage": "archive",
            "status": "published",
            "raw_content": "旧内容",
        },
    ).json()
    old_id = created["id"]

    home_ids = [p["id"] for p in client.get("/api/patches", params={"include_archive": "false"}).json()]
    assert old_id not in home_ids
    all_ids = [p["id"] for p in client.get("/api/patches", params={"include_archive": "true"}).json()]
    assert old_id in all_ids
    arch_ids = [p["id"] for p in client.get("/api/patches", params={"release_stage": "archive"}).json()]
    assert arch_ids == [old_id]


def test_single_patch_and_mode_isolation(client: TestClient):
    # 单版本 12-10 + 烽火地带：不应混入 11-05 赛季开启或全面战场/黑潮爆破专属条目
    res = client.get(
        "/api/changes",
        params={"patch_id": PATCH_S12_MID_ID, "mode": "hazard", "page_size": 50},
    )
    assert res.status_code == 200
    items = res.json()["items"]
    names = {it["target_name"] for it in items}

    assert "纵横巅峰赛" in names
    assert "RM277突击步枪" in names
    assert "盾式破障器" in names
    assert "野火（维罗妮卡·卡尔多佐）" not in names  # 属于 11-05 公告，不能混入
    assert "深空镀铬枪管" not in names  # 仅全面战场
    assert "CAR-15突击步枪" not in names  # 仅黑潮爆破
    assert "阿萨拉暖冬节限时活动" not in names  # 隐藏活动

    for it in items:
        assert it["patch_id"] == PATCH_S12_MID_ID
        assert "hazard" in it["modes"] or "all" in it["modes"]


def test_new_content_category_and_cross_entity_search(client: TestClient):
    # 11-05 新增内容包含野火、AN94 与 5 种新弹药（含引爆弹/爆炸弹、灼烧弹/燃烧弹）
    res_new = client.get(
        "/api/changes",
        params={"patch_id": PATCH_S12_LAUNCH_ID, "mode": "hazard", "category": "content"},
    )
    names = {it["target_name"] for it in res_new.json()["items"]}
    assert "野火（维罗妮卡·卡尔多佐）" in names
    assert "AN94突击步枪" in names
    assert ".300BLK TIV（引爆弹）" in names
    assert ".300BLK TTV（引爆弹）" in names
    assert "5.56*45mm CINDER（灼烧弹）" in names
    assert "9*19mm 7N30（穿甲弹）" in names
    assert "5.45mm SPALL（穿甲弹）" in names
    assert "超临界模式" in names
    assert "天际港" not in names  # 仅全面战场

    # 搜“爆炸弹”与“引爆弹”均能命中 .300BLK TIV / TTV
    res_exp = client.get("/api/changes", params={"patch_id": PATCH_S12_LAUNCH_ID, "mode": "hazard", "q": "爆炸弹"})
    assert res_exp.json()["total"] == 2

    # 搜“露娜”命中关联弹药 CINDER 燃烧弹
    res_luna = client.get("/api/changes", params={"mode": "all", "q": "露娜"})
    assert "5.56×45mm CINDER 燃烧弹" in [it["target_name"] for it in res_luna.json()["items"]]

    # 搜“野火”跨 11-05 新增与 12-10 加强均能命中
    res_wf = client.get("/api/changes", params={"mode": "all", "q": "野火"})
    assert res_wf.json()["total"] == 4

    # 收集品筛选
    res_col = client.get("/api/changes", params={"mode": "hazard", "target_type": "collectible"})
    assert res_col.json()["total"] == 1


def test_private_research_note_is_masked_on_backend(client: TestClient):
    res = client.get("/api/changes", params={"mode": "hazard", "target_type": "collectible"})
    item = res.json()["items"][0]
    assert item["research_note"] is None
    assert item["has_public_note"] is False
    assert "is_note_public" not in item

    res_noted = client.get("/api/changes", params={"mode": "all", "has_note": "true", "page_size": 50})
    noted_ids = {it["id"] for it in res_noted.json()["items"]}
    assert item["id"] not in noted_ids
    assert len(noted_ids) == 5

    admin_res = client.get(
        "/api/admin/changes", params={"patch_id": PATCH_S12_MID_ID}, headers=ADMIN_HEADERS
    )
    admin_col = next(x for x in admin_res.json() if x["id"] == item["id"])
    assert admin_col["is_note_public"] is False
    assert "私密批注" in (admin_col["research_note"] or "")


def test_admin_auth_and_full_crud_flow(client: TestClient):
    assert client.post("/api/admin/verify").status_code == 401
    assert client.post("/api/admin/verify", headers={"X-Admin-Token": "wrong"}).status_code == 401
    assert client.post("/api/admin/verify", headers=ADMIN_HEADERS).status_code == 200

    create_res = client.post(
        "/api/admin/patches",
        headers=ADMIN_HEADERS,
        json={
            "title": "测试热更",
            "patch_date": "2026-12-20",
            "patch_type": "hotfix",
            "release_stage": "upcoming",
            "raw_content": "骨架狙击枪托操速 +2",
        },
    )
    assert create_res.status_code == 201
    pid = create_res.json()["id"]
    assert create_res.json()["release_stage"] == "upcoming"

    c_res = client.post(
        "/api/admin/changes",
        headers=ADMIN_HEADERS,
        json={
            "patch_id": pid,
            "target_type": "attachment",
            "target_name": "骨架狙击枪托",
            "modes": ["hazard"],
            "attribute_raw": "操控速度",
            "value_type": "exact",
            "value_before": "4",
            "value_after": "6",
            "value_before_num": 4,
            "value_after_num": 6,
            "direction": "buff",
            "change_summary": "骨架狙击枪托操速 +2",
            "raw_snippet": "骨架狙击枪托操速 +2",
            "research_note": "先私密记一下",
        },
    )
    assert c_res.status_code == 201
    assert c_res.json()["delta_num"] == 2.0
    assert c_res.json()["is_note_public"] is False

    del_res = client.delete(f"/api/admin/patches/{pid}", headers=ADMIN_HEADERS)
    assert del_res.status_code == 204
    assert client.get("/api/changes", params={"q": "骨架狙击枪托"}).json()["total"] == 0


def test_parse_endpoint_returns_400_when_api_key_missing(client: TestClient):
    res = client.post(f"/api/admin/patches/{PATCH_UPCOMING_DRAFT_ID}/parse", headers=ADMIN_HEADERS)
    assert res.status_code == 400
    assert "LLM_API_KEY" in res.json()["detail"]


def test_parser_keeps_content_visible_and_hides_event(db_session):
    long_text = "【一、武器】\n" + ("测试文本。" * 600) + "\n\n【二、干员】\n" + ("另一段文本。" * 600)
    assert len(split_announcement(long_text, max_chars=2000)) >= 2

    patch = db_session.get(Patch, PATCH_UPCOMING_DRAFT_ID)
    assert patch is not None

    mock_json = {
        "summary": "测试热更：新增干员与配件操速优化。",
        "items": [
            {
                "category": "content",
                "modes": ["all"],
                "target_type": "operator",
                "target_name": "新干员测试",
                "attribute_raw": "全新干员实装",
                "value_type": "mechanic",
                "direction": "new",
                "change_summary": "新增突击干员测试",
                "raw_snippet": "新增突击干员测试",
            },
            {
                "category": "balance",
                "modes": ["hazard"],
                "target_type": "attachment",
                "target_name": "骨架狙击枪托",
                "attribute_raw": "操纵速度",
                "attribute_std": "操纵速度",
                "value_type": "exact",
                "value_before": "4",
                "value_after": "6",
                "value_before_num": 4,
                "value_after_num": 6,
                "direction": "buff",
                "change_summary": "骨架狙击枪托操控速度 +2",
                "raw_snippet": "骨架狙击枪托操控速度 +2",
            },
            {
                "category": "event",
                "modes": ["all"],
                "target_type": "other",
                "target_name": "签到活动",
                "attribute_raw": "活动",
                "value_type": "mechanic",
                "direction": "new",
                "change_summary": "签到活动开启",
                "raw_snippet": "签到活动开启",
            },
        ],
    }

    # 用简短清晰文本测试单次单元解析（避免多单元重复触发同一个 mock）
    patch.raw_content = (
        "# 【测试热更】\n"
        "- [全模式] 新增突击干员测试\n"
        "- [烽火地带] 骨架狙击枪托：操纵速度由 4 提升至 6\n"
        "- [全模式] 签到活动开启"
    )
    db_session.commit()

    def fake_caller(_sys: str, _usr: str) -> LLMCallResult:
        # 补上对应 source_block_ids (L002/L003/L004)
        mock_json["items"][0]["source_block_ids"] = ["L002"]
        mock_json["items"][1]["source_block_ids"] = ["L003"]
        mock_json["items"][2]["source_block_ids"] = ["L004"]
        return LLMCallResult(
            content=f"```json\n{json.dumps(mock_json, ensure_ascii=False)}\n```",
            prompt_tokens=150,
            output_tokens=260,
        )

    job, items, audit = parse_patch_with_llm(db_session, patch, caller=fake_caller)
    assert job.status == "success"
    assert job.prompt_version == "v2.0"
    assert job.parsed_count == 3
    assert audit["coverage_ratio"] == 1.0
    assert audit["missing_count"] == 0

    by_name = {x.target_name: x for x in items}
    # content 新增实装内容必须默认展示！
    assert by_name["新干员测试"].is_visible == 1
    assert by_name["骨架狙击枪托"].attribute_std == "操控速度"
    assert by_name["骨架狙击枪托"].delta_num == 2.0
    # event 活动默认隐藏
    assert by_name["签到活动"].is_visible == 0
    assert db_session.query(ParseJob).filter(ParseJob.patch_id == PATCH_UPCOMING_DRAFT_ID).count() == 1


def test_parser_v2_targeted_retry_recovers_missed_ammo(db_session):
    patch = Patch(
        title="弹药补抽测试",
        patch_date="2026-12-20",
        patch_type="season",
        release_stage="upcoming",
        raw_content="# 【新增弹药】\n● 新增.300BLK TIV 引爆弹\n● 新增.300BLK TTV 引爆弹",
    )
    db_session.add(patch)
    db_session.commit()

    calls: list[str] = []

    def flaky_caller(_sys: str, user_prompt: str) -> LLMCallResult:
        calls.append(user_prompt)
        if len(calls) == 1:
            # 第一轮故意漏掉 L003 (.300BLK TTV)
            payload = {
                "items": [
                    {
                        "category": "content",
                        "modes": ["hazard"],
                        "target_type": "ammo",
                        "target_name": ".300BLK TIV",
                        "attribute_raw": "新增引爆弹",
                        "value_type": "mechanic",
                        "direction": "new",
                        "change_summary": "新增 .300BLK TIV 引爆弹",
                        "raw_snippet": "● 新增.300BLK TIV 引爆弹",
                        "source_block_ids": ["L002"],
                    }
                ],
                "ignored_blocks": [],
            }
        else:
            # 确认补抽 prompt 明确指出了未覆盖行号 L003
            assert "L003" in user_prompt
            payload = {
                "items": [
                    {
                        "category": "content",
                        "modes": ["hazard"],
                        "target_type": "ammo",
                        "target_name": ".300BLK TTV",
                        "attribute_raw": "新增引爆弹",
                        "value_type": "mechanic",
                        "direction": "new",
                        "change_summary": "新增 .300BLK TTV 引爆弹",
                        "raw_snippet": "● 新增.300BLK TTV 引爆弹",
                        "source_block_ids": ["L003"],
                    }
                ],
                "ignored_blocks": [],
            }
        return LLMCallResult(content=json.dumps(payload, ensure_ascii=False), prompt_tokens=50, output_tokens=80)

    job, items, audit = parse_patch_with_llm(db_session, patch, caller=flaky_caller)
    assert len(calls) == 2
    assert {it.target_name for it in items} == {".300BLK TIV", ".300BLK TTV"}
    assert audit["coverage_ratio"] == 1.0
    assert audit["missing_count"] == 0
    assert job.audit_json is not None


def test_fetcher_bbcode_and_host_whitelist():
    import html as hmod

    md, imgs = bbcode_to_markdown(
        "[h1][b]【玩法更新】[/b][/h1][p]●&nbsp;新增.300BLK TIV[/p][img]https://example.com/a.png[/img]"
    )
    assert "# 【玩法更新】" in md
    assert "● 新增.300BLK TIV" in md
    assert imgs == 1

    store = json.dumps(
        [
            {
                "rtime32_start_time": 1793836800,
                "announcement_body": {
                    "headline": "测试公告",
                    "body": "[h2]新增弹药[/h2][p]● 新增.300BLK TIV[/p]",
                },
            }
        ],
        ensure_ascii=False,
    )
    fake_html = f'<div data-partnereventstore="{hmod.escape(store, quote=True)}"></div>'
    parsed = parse_steam_event_html(fake_html, "https://store.steampowered.com/news/app/2507950/view/1?l=schinese")
    assert parsed.title == "测试公告"
    assert "## 新增弹药" in parsed.raw_content

    with pytest.raises(FetchError, match="白名单"):
        fetch_official_announcement("http://127.0.0.1:8000/secret")
    with pytest.raises(FetchError, match="JS 动态渲染"):
        fetch_official_announcement("https://df.qq.com/cp/a20240906main/newsdetail.html?id=123")


def test_segmenter_mode_stack_and_auditor():
    text = (
        "干员朋友们好：\n"
        "# 【玩法更新】\n"
        "## AZ3（烽火地带）\n"
        "● 新增超临界\n"
        "## 【新增弹药】\n"
        "● 新增.300BLK TIV\n"
        "○ 拥有4级穿透水平的引爆弹；\n"
        "● 新增.300BLK TTV\n"
    )
    blocks, units = segment_announcement(text)
    assert blocks[0].kind == "boilerplate"
    ammo_unit = next(u for u in units if "【新增弹药】" in u.heading_path)
    # 兄弟小节 AZ3 的 hazard 不能串到 【新增弹药】
    assert ammo_unit.inferred_mode is None

    assert "TIV" in extract_key_tokens("● 新增.300BLK TIV")
    assert "引爆弹" in extract_key_tokens("○ 拥有4级穿透水平的引爆弹；")

    bad_item = {
        "id": "1",
        "target_name": "配套弹药",
        "parent_name": None,
        "attribute_raw": "新增",
        "change_summary": "新增多种弹药",
        "value_before": None,
        "value_after": None,
        "raw_snippet": "",
        "source_block_ids": ["L006"],
    }
    rep = audit_parse_result(text, [bad_item], [], blocks=blocks)
    assert rep["warning_count"] == 1
    assert "TIV" in rep["entity_warnings"][0]["missing_tokens"]
    assert "L008" in rep["missing_block_ids"]


def test_admin_audit_and_fetch_endpoints(client: TestClient):
    res_fetch = client.post(
        "/api/admin/fetch-url",
        headers=ADMIN_HEADERS,
        json={"url": "https://df.qq.com/cp/a20240906main/newsdetail.html?id=123"},
    )
    assert res_fetch.status_code == 400
    assert "JS 动态渲染" in res_fetch.json()["detail"]

    res_audit = client.get(f"/api/admin/patches/{PATCH_S12_LAUNCH_ID}/audit", headers=ADMIN_HEADERS)
    assert res_audit.status_code == 200
    body = res_audit.json()
    assert body["substantive_blocks"] > 0
    assert "L076" in body["covered_block_ids"]


def test_static_export_strictly_sanitizes_private_and_draft_data(db_session, tmp_path):
    snapshot, stats = build_public_snapshot(db_session)
    assert stats.exported_patches == 2
    assert stats.skipped_patches == 1
    assert stats.exported_changes == 26
    assert stats.skipped_hidden_changes == 2
    assert stats.masked_private_notes == 1
    assert stats.public_notes == 5

    raw_text = json.dumps(snapshot, ensure_ascii=False)
    changes_text = json.dumps(snapshot["changes"], ensure_ascii=False)
    assert PATCH_UPCOMING_DRAFT_ID not in raw_text
    assert "下版本预告测试模板" not in raw_text
    assert "仅后台自己可见" not in raw_text
    assert "均绝对不会泄露它" not in raw_text
    assert "is_note_public" not in raw_text
    assert "test-secret-token" not in raw_text
    assert "阿萨拉暖冬节限时活动" not in changes_text
    assert "影之刃零" not in changes_text
    assert "野火（维罗妮卡·卡尔多佐）" in changes_text
    col = next(c for c in snapshot["changes"] if c["target_type"] == "collectible")
    assert col["research_note"] is None
    assert col["has_public_note"] is False

    out_file = tmp_path / "public_snapshot.json"
    export_public_snapshot(db_session, out_file)
    loaded = json.loads(out_file.read_text(encoding="utf-8"))
    assert len(loaded["patches"]) == 2
    assert len(loaded["changes"]) == 26
