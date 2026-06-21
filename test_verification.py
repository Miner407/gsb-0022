import os
import sys
import csv
import tempfile
import traceback


TEST_DB_PATH = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "test_repair_tracker.db"
)
os.environ["REPAIR_TRACKER_DB"] = TEST_DB_PATH


PASS = 0
FAIL = 0


def test(name):
    def decorator(func):
        def wrapper():
            global PASS, FAIL
            print(f"  测试: {name} ... ", end="")
            try:
                func()
                PASS += 1
                print("PASS")
                return True
            except AssertionError as e:
                FAIL += 1
                print(f"FAIL - {e}")
                return False
            except Exception as e:
                FAIL += 1
                print(f"ERROR - {e}")
                traceback.print_exc()
                return False
        return wrapper
    return decorator


def setup():
    if os.path.exists(TEST_DB_PATH):
        os.remove(TEST_DB_PATH)
    import db
    db.init_db()


def teardown():
    if os.path.exists(TEST_DB_PATH):
        os.remove(TEST_DB_PATH)


@test("数据库初始化")
def t_init_db():
    import db
    import services
    db.init_db()
    projects = services.list_projects()
    assert isinstance(projects, list)
    assert len(projects) == 0


@test("环境变量指定数据库路径")
def t_env_db_path():
    import db
    assert db.get_db_path() == TEST_DB_PATH
    assert os.environ["REPAIR_TRACKER_DB"] == TEST_DB_PATH


@test("新增维修项目")
def t_create_project():
    import services
    pid = services.create_project(
        name="测试维修",
        room="书房",
        budget=1000,
        supplier_quote=950,
        status="pending",
        payment_status="unpaid",
        notes="测试备注",
    )
    assert pid > 0
    p = services.get_project(pid)
    assert p is not None
    assert p["name"] == "测试维修"
    assert p["room"] == "书房"
    assert p["budget"] == 1000
    assert p["supplier_quote"] == 950
    assert p["status"] == "pending"
    assert p["payment_status"] == "unpaid"
    assert p["actual_cost"] == 0
    assert p["notes"] == "测试备注"
    assert p["over_budget"] is False


@test("修改支出金额")
def t_update_actual_cost():
    import services
    pid = services.create_project(
        name="修改支出测试",
        room="客厅",
        budget=2000,
    )
    ok = services.update_project(pid, actual_cost=500)
    assert ok is True
    p = services.get_project(pid)
    assert p["actual_cost"] == 500
    assert p["remaining_budget"] == 1500
    assert p["over_budget"] is False


@test("超预算判断 - 未超预算")
def t_over_budget_false():
    import services
    pid = services.create_project(
        name="预算内项目",
        room="厨房",
        budget=3000,
        actual_cost=2500,
    )
    p = services.get_project(pid)
    assert p["over_budget"] is False
    assert p["remaining_budget"] == 500


@test("超预算判断 - 超预算")
def t_over_budget_true():
    import services
    pid = services.create_project(
        name="超预算项目",
        room="卫生间",
        budget=1000,
        actual_cost=1500,
    )
    p = services.get_project(pid)
    assert p["over_budget"] is True
    assert p["remaining_budget"] == -500


@test("超预算判断 - 预算为 0 不算超预算")
def t_over_budget_zero():
    import services
    pid = services.create_project(
        name="零预算项目",
        room="阳台",
        budget=0,
        actual_cost=500,
    )
    p = services.get_project(pid)
    assert p["over_budget"] is False


@test("付款状态流转 - unpaid -> partial")
def t_payment_unpaid_to_partial():
    import services
    pid = services.create_project(
        name="付款流转测试1",
        room="次卧",
        budget=1000,
        actual_cost=0,
    )
    services.add_payment(pid, 300, "部分付款")
    p = services.get_project(pid)
    assert p["actual_cost"] == 300
    assert p["payment_status"] == "partial"


@test("付款状态流转 - partial -> paid (达预算)")
def t_payment_partial_to_paid():
    import services
    pid = services.create_project(
        name="付款流转测试2",
        room="主卧",
        budget=1000,
        actual_cost=0,
    )
    services.add_payment(pid, 500, "首付")
    services.add_payment(pid, 500, "尾款")
    p = services.get_project(pid)
    assert p["actual_cost"] == 1000
    assert p["payment_status"] == "paid"


@test("付款状态流转 - 超预算也标记 paid")
def t_payment_over_budget_paid():
    import services
    pid = services.create_project(
        name="付款流转测试3",
        room="餐厅",
        budget=1000,
        actual_cost=0,
    )
    services.add_payment(pid, 1200, "全款含追加")
    p = services.get_project(pid)
    assert p["actual_cost"] == 1200
    assert p["payment_status"] == "paid"
    assert p["over_budget"] is True


@test("按房间筛选")
def t_filter_by_room():
    import services
    unique_room_kitchen = "__测试_厨房_filter__"
    unique_room_living = "__测试_客厅_filter__"
    services.create_project(name="厨房项目", room=unique_room_kitchen, budget=100)
    services.create_project(name="客厅项目", room=unique_room_living, budget=200)
    services.create_project(name="厨房项目2", room=unique_room_kitchen, budget=300)
    kitchen = services.list_projects(room=unique_room_kitchen)
    assert len(kitchen) == 2, f"期望 2 个项目，实际 {len(kitchen)}"
    rooms = {p["room"] for p in kitchen}
    assert rooms == {unique_room_kitchen}


@test("按项目状态筛选")
def t_filter_by_status():
    import services
    unique_room = "__测试_状态筛选房间__"
    services.create_project(name="待处理_filter", room=unique_room, budget=100, status="pending")
    services.create_project(name="进行中_filter", room=unique_room, budget=200, status="in_progress")
    services.create_project(name="已完成_filter", room=unique_room, budget=300, status="completed")
    pending = services.list_projects(room=unique_room, status="pending")
    assert len(pending) == 1, f"期望 1 个 pending，实际 {len(pending)}"
    assert pending[0]["status"] == "pending"


@test("按付款状态筛选")
def t_filter_by_payment():
    import services
    services.create_project(name="未付款", room="车库", budget=100, payment_status="unpaid")
    services.create_project(name="部分付", room="车库", budget=200, payment_status="partial")
    services.create_project(name="已付清", room="车库", budget=300, payment_status="paid")
    unpaid = services.list_projects(payment_status="unpaid")
    assert all(p["payment_status"] == "unpaid" for p in unpaid)


@test("按超预算筛选")
def t_filter_over_budget():
    import services
    services.create_project(name="预算内", room="阁楼", budget=1000, actual_cost=500)
    services.create_project(name="超预算", room="阁楼", budget=1000, actual_cost=1500)
    over = services.list_projects(over_budget=True)
    assert len(over) >= 1
    assert all(p["over_budget"] for p in over)
    under = services.list_projects(over_budget=False)
    assert all(not p["over_budget"] for p in under)


@test("超预算报告")
def t_over_budget_report():
    import services
    services.create_project(name="报告-预算内", room="地下室", budget=2000, actual_cost=1000)
    services.create_project(name="报告-超预算", room="地下室", budget=1000, actual_cost=1800)
    report = services.over_budget_report()
    assert len(report) >= 1
    assert all(p["over_budget"] for p in report)
    amounts = [p["actual_cost"] - p["budget"] for p in report]
    assert amounts == sorted(amounts, reverse=True), "应按超出金额降序排列"


@test("月度支出汇总")
def t_monthly_summary():
    import services
    from datetime import datetime
    year = datetime.now().year
    services.create_project(name="月度测试1", room="玄关", budget=500, actual_cost=300)
    services.create_project(name="月度测试2", room="玄关", budget=1500, actual_cost=2000)
    summary = services.monthly_summary(year)
    assert isinstance(summary, list)
    assert len(summary) >= 1
    total_actual = sum(s["total_actual"] or 0 for s in summary)
    assert total_actual >= 2300


@test("列出所有房间")
def t_list_rooms():
    import services
    services.create_project(name="A", room="独特房间A", budget=100)
    services.create_project(name="B", room="独特房间B", budget=200)
    rooms = services.list_rooms()
    assert "独特房间A" in rooms
    assert "独特房间B" in rooms


@test("更新项目状态")
def t_update_status():
    import services
    pid = services.create_project(name="状态变更", room="杂物间", budget=500, status="pending")
    services.update_project(pid, status="in_progress")
    p = services.get_project(pid)
    assert p["status"] == "in_progress"
    services.update_project(pid, status="completed")
    p = services.get_project(pid)
    assert p["status"] == "completed"


@test("删除项目")
def t_delete_project():
    import services
    pid = services.create_project(name="待删除", room="储物间", budget=100)
    assert services.get_project(pid) is not None
    ok = services.delete_project(pid)
    assert ok is True
    assert services.get_project(pid) is None


@test("无效状态值校验")
def t_invalid_status():
    import services
    try:
        services.create_project(name="无效状态", room="书房", budget=100, status="invalid")
        assert False, "应当抛出 ValueError"
    except ValueError:
        pass


@test("导出 CSV")
def t_export_csv():
    import services
    pid = services.create_project(
        name="CSV导出测试",
        room="花园",
        budget=1000,
        supplier_quote=900,
        actual_cost=1100,
        status="completed",
        payment_status="paid",
        notes="CSV备注",
    )
    tmp = tempfile.NamedTemporaryFile(mode="w", suffix=".csv", delete=False, encoding="utf-8-sig")
    tmp.close()
    try:
        count = services.export_csv(tmp.name)
        assert count >= 1
        with open(tmp.name, "r", encoding="utf-8-sig") as f:
            reader = csv.DictReader(f)
            rows = list(reader)
        assert len(rows) >= 1
        headers = reader.fieldnames
        assert "name" in headers
        assert "room" in headers
        assert "budget" in headers
        assert "actual_cost" in headers
        assert "over_budget" in headers
        target = next((r for r in rows if r["name"] == "CSV导出测试"), None)
        assert target is not None
        assert target["room"] == "花园"
        assert target["over_budget"] == "True"
    finally:
        if os.path.exists(tmp.name):
            os.remove(tmp.name)


@test("付款记录持久化")
def t_payment_records():
    import services
    pid = services.create_project(name="付款记录测试", room="车库", budget=2000)
    services.add_payment(pid, 500, "第一笔")
    services.add_payment(pid, 700, "第二笔")
    pays = services.get_payments(pid)
    assert len(pays) == 2
    total = sum(p["amount"] for p in pays)
    assert total == 1200


@test("单个项目重算实际支出")
def t_recalculate_single():
    import services
    pid = services.create_project(name="重算测试1", room="游戏室", budget=1000, actual_cost=9999)
    services.add_payment(pid, 300, "首付款")
    services.add_payment(pid, 500, "二期款")
    result = services.recalculate_project(pid)
    assert result["before"]["actual_cost"] == 9999 + 800
    assert result["after"]["actual_cost"] == 800
    assert result["after"]["payment_status"] == "partial"
    assert result["diff"] == 800 - (9999 + 800)
    p = services.get_project(pid)
    assert p["actual_cost"] == 800


@test("重算全部项目")
def t_recalculate_all():
    import services
    pid1 = services.create_project(name="批量重算1", room="娱乐室", budget=500, actual_cost=0)
    pid2 = services.create_project(name="批量重算2", room="娱乐室", budget=500, actual_cost=0)
    services.add_payment(pid1, 250, "首付")
    services.add_payment(pid2, 500, "全款")
    results = services.recalculate_all()
    ids = [r["project_id"] for r in results]
    assert pid1 in ids and pid2 in ids
    r1 = next(r for r in results if r["project_id"] == pid1)
    r2 = next(r for r in results if r["project_id"] == pid2)
    assert r1["after"]["actual_cost"] == 250
    assert r1["after"]["payment_status"] == "partial"
    assert r2["after"]["actual_cost"] == 500
    assert r2["after"]["payment_status"] == "paid"


@test("示例数据初始化 - 项目详情实际支出与付款明细合计一致")
def t_sample_data_payments_consistency():
    import init_sample_data
    init_sample_data.init_sample_data(clear_existing=True)
    import services
    projects = services.list_projects()
    assert len(projects) == 7, f"期望 7 个项目，实际 {len(projects)}"
    for p in projects:
        pays = services.get_payments(p["id"])
        pays_total = sum(x["amount"] for x in pays)
        assert abs(p["actual_cost"] - pays_total) < 1e-6, \
            f"项目 #{p['id']} {p['name']}: actual_cost={p['actual_cost']} != 付款合计={pays_total}"


@test("示例数据初始化 - 超预算报告排序正确（按超出金额降序）")
def t_sample_data_over_budget_sorting():
    import services
    report = services.over_budget_report()
    assert len(report) >= 2, f"期望至少 2 个超预算项目，实际 {len(report)}"
    over_amounts = [p["actual_cost"] - p["budget"] for p in report]
    assert over_amounts == sorted(over_amounts, reverse=True), \
        f"超预算报告未按超出金额降序排列: {over_amounts}"


@test("示例数据初始化 - 月度汇总总额与项目实际支出合计一致")
def t_sample_data_monthly_summary_total():
    from datetime import datetime
    import services
    year = datetime.now().year
    summary = services.monthly_summary(year)
    summary_total = sum(s["total_actual"] or 0 for s in summary)
    projects = services.list_projects()
    projects_total = sum(p["actual_cost"] for p in projects)
    assert abs(summary_total - projects_total) < 1e-6, \
        f"月度汇总总额 {summary_total} != 项目实际支出合计 {projects_total}"


@test("示例数据初始化 - 超预算报告中的实际支出与项目详情一致")
def t_sample_data_report_matches_project():
    import services
    report = services.over_budget_report()
    for rp in report:
        p = services.get_project(rp["id"])
        assert abs(rp["actual_cost"] - p["actual_cost"]) < 1e-6, \
            f"超预算报告 #{rp['id']} 实际支出 {rp['actual_cost']} != 项目详情 {p['actual_cost']}"
        assert abs(rp["budget"] - p["budget"]) < 1e-6
        assert rp["name"] == p["name"]


@test("示例数据初始化 - 有付款记录的项目 payment_status 正确")
def t_sample_data_payment_status():
    import services
    projects = services.list_projects()
    for p in projects:
        pays = services.get_payments(p["id"])
        pays_total = sum(x["amount"] for x in pays)
        if pays_total == 0:
            expected = "unpaid"
        elif p["budget"] > 0 and pays_total >= p["budget"]:
            expected = "paid"
        else:
            expected = "partial"
        assert p["payment_status"] == expected, \
            f"项目 #{p['id']} {p['name']}: 付款状态 {p['payment_status']} != 期望 {expected} (付款合计 {pays_total}, 预算 {p['budget']})"


def main():
    global PASS, FAIL
    print("=" * 60)
    print("家庭维修预算追踪器 - 功能验证脚本")
    print("=" * 60)
    print()

    print("[1/3] 清理旧测试数据库...")
    setup()
    print("      完成。")
    print()

    print("[2/3] 运行测试套件...")
    print()
    tests = [
        t_init_db,
        t_env_db_path,
        t_create_project,
        t_update_actual_cost,
        t_over_budget_false,
        t_over_budget_true,
        t_over_budget_zero,
        t_payment_unpaid_to_partial,
        t_payment_partial_to_paid,
        t_payment_over_budget_paid,
        t_filter_by_room,
        t_filter_by_status,
        t_filter_by_payment,
        t_filter_over_budget,
        t_over_budget_report,
        t_monthly_summary,
        t_list_rooms,
        t_update_status,
        t_delete_project,
        t_invalid_status,
        t_export_csv,
        t_payment_records,
        t_recalculate_single,
        t_recalculate_all,
        t_sample_data_payments_consistency,
        t_sample_data_over_budget_sorting,
        t_sample_data_monthly_summary_total,
        t_sample_data_report_matches_project,
        t_sample_data_payment_status,
    ]
    for t_fn in tests:
        t_fn()
    print()

    print("[3/3] 清理测试数据...")
    teardown()
    print("      完成。")
    print()

    print("=" * 60)
    print(f"测试结果: {PASS} 通过, {FAIL} 失败")
    print("=" * 60)

    return 0 if FAIL == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
