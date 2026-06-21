import argparse
import sys
import io
from datetime import datetime

import db
import services


def _configure_encoding():
    if sys.platform == "win32":
        try:
            sys.stdout.reconfigure(encoding="utf-8")
            sys.stderr.reconfigure(encoding="utf-8")
        except Exception:
            pass


_configure_encoding()
CURRENCY = "￥"


def _print_project(p, verbose: bool = False):
    over_flag = " [超预算!]" if p["over_budget"] else ""
    print(f"[{p['id']}] {p['name']} - {p['room']}")
    print(f"    预算: {CURRENCY}{p['budget']:.2f} | 实际: {CURRENCY}{p['actual_cost']:.2f} | 剩余: {CURRENCY}{p['remaining_budget']:.2f}{over_flag}")
    if p["supplier_quote"] is not None:
        print(f"    供应商报价: {CURRENCY}{p['supplier_quote']:.2f}")
    print(f"    状态: {p['status']} | 付款: {p['payment_status']}")
    if p["notes"]:
        print(f"    备注: {p['notes']}")
    if verbose:
        print(f"    创建: {p['created_at']} | 更新: {p['updated_at']}")
    print()


def cmd_init(args):
    db.init_db()
    print(f"数据库已初始化: {db.get_db_path()}")


def cmd_create(args):
    pid = services.create_project(
        name=args.name,
        room=args.room,
        budget=args.budget,
        supplier_quote=args.quote,
        actual_cost=args.actual,
        status=args.status,
        payment_status=args.payment,
        notes=args.notes,
    )
    print(f"已创建项目 #{pid}: {args.name}")


def cmd_list(args):
    projects = services.list_projects(
        room=args.room,
        status=args.status,
        over_budget=args.over_budget,
        payment_status=args.payment,
    )
    if not projects:
        print("没有找到匹配的项目。")
        return
    print(f"共 {len(projects)} 个项目:\n")
    for p in projects:
        _print_project(p, verbose=args.verbose)


def cmd_show(args):
    p = services.get_project(args.id)
    if not p:
        print(f"项目 #{args.id} 不存在。")
        sys.exit(1)
    _print_project(p, verbose=True)
    payments = services.get_payments(args.id)
    if payments:
        print("付款记录:")
        for pay in payments:
            print(f"  [{pay['payment_date']}] {CURRENCY}{pay['amount']:.2f}", end="")
            if pay["notes"]:
                print(f" - {pay['notes']}", end="")
            print()


def cmd_update(args):
    fields = {}
    if args.name is not None:
        fields["name"] = args.name
    if args.room is not None:
        fields["room"] = args.room
    if args.budget is not None:
        fields["budget"] = args.budget
    if args.quote is not None:
        fields["supplier_quote"] = args.quote
    if args.actual is not None:
        fields["actual_cost"] = args.actual
    if args.status is not None:
        fields["status"] = args.status
    if args.payment is not None:
        fields["payment_status"] = args.payment
    if args.notes is not None:
        fields["notes"] = args.notes

    if services.update_project(args.id, **fields):
        print(f"已更新项目 #{args.id}")
    else:
        print(f"项目 #{args.id} 不存在或未提供更新字段。")
        sys.exit(1)


def cmd_delete(args):
    if services.delete_project(args.id):
        print(f"已删除项目 #{args.id}")
    else:
        print(f"项目 #{args.id} 不存在。")
        sys.exit(1)


def cmd_pay(args):
    services.add_payment(args.id, args.amount, args.notes)
    print(f"已记录付款 {CURRENCY}{args.amount:.2f} 到项目 #{args.id}")


def cmd_summary(args):
    summary = services.monthly_summary(args.year)
    if not summary:
        print(f"{args.year} 年没有支出记录。")
        return
    print(f"\n=== {args.year} 年月度支出汇总 ===\n")
    print(f"{'月份':>4}  {'项目数':>6}  {'总预算':>12}  {'实际支出':>12}  {'超预算数':>8}")
    print("-" * 55)
    total_budget = total_actual = 0
    for s in summary:
        total_budget += s["total_budget"] or 0
        total_actual += s["total_actual"] or 0
        print(
            f"{s['month']:>4}  "
            f"{s['project_count']:>6}  "
            f"{CURRENCY}{s['total_budget'] or 0:>10.2f}  "
            f"{CURRENCY}{s['total_actual'] or 0:>10.2f}  "
            f"{s['over_budget_count']:>8}"
        )
    print("-" * 55)
    print(f"{'合计':>4}  {'':>6}  {CURRENCY}{total_budget:>10.2f}  {CURRENCY}{total_actual:>10.2f}")
    print()


def cmd_report(args):
    projects = services.over_budget_report()
    if not projects:
        print("太棒了！目前没有超预算项目。")
        return
    print(f"\n=== 超预算报告 ({len(projects)} 个项目) ===\n")
    for p in projects:
        over = p["actual_cost"] - p["budget"]
        print(f"[{p['id']}] {p['name']} - {p['room']}")
        print(f"    预算: {CURRENCY}{p['budget']:.2f} | 实际: {CURRENCY}{p['actual_cost']:.2f} | 超出: {CURRENCY}{over:.2f}")
        print()


def cmd_export(args):
    count = services.export_csv(args.output)
    print(f"已导出 {count} 条记录到 {args.output}")


def cmd_recalculate(args):
    if args.id is not None:
        p = services.get_project(args.id)
        if not p:
            print(f"项目 #{args.id} 不存在。")
            sys.exit(1)
        results = [services.recalculate_project(args.id)]
    else:
        results = services.recalculate_all()

    changed = [r for r in results if r["diff"] != 0 or r["before"]["payment_status"] != r["after"]["payment_status"]]
    unchanged = len(results) - len(changed)

    print(f"\n=== 付款记录重算结果（共 {len(results)} 个项目）===\n")
    print(f"{'ID':>4}  {'项目名称':<20}  {'付款笔数':>8}  {'重算前实际':>12}  {'重算后实际':>12}  {'差额':>10}  {'付款状态变更':<20}")
    print("-" * 108)
    total_diff = 0.0
    for r in results:
        diff_str = f"{CURRENCY}{r['diff']:>+10.2f}"
        status_change = f"{r['before']['payment_status']} -> {r['after']['payment_status']}" \
            if r['before']['payment_status'] != r['after']['payment_status'] else "-"
        print(
            f"{r['project_id']:>4}  "
            f"{r['project_name']:<20}  "
            f"{r['payment_count']:>8}  "
            f"{CURRENCY}{r['before']['actual_cost']:>10.2f}  "
            f"{CURRENCY}{r['after']['actual_cost']:>10.2f}  "
            f"{diff_str}  "
            f"{status_change:<20}"
        )
        total_diff += r["diff"]
    print("-" * 108)
    print(f"{'合计':>4}  {'':<20}  {'':>8}  {'':>12}  {'':>12}  {CURRENCY}{total_diff:>+10.2f}")
    print()
    if changed:
        print(f"⚠️  发现 {len(changed)} 个项目存在数据不一致，已自动修正。")
    else:
        print(f"✅ 所有项目数据一致，无需修正（{unchanged} 个项目）。")
    print()


def cmd_rooms(args):
    rooms = services.list_rooms()
    if not rooms:
        print("暂无房间数据。")
        return
    print("房间列表:")
    for r in rooms:
        print(f"  - {r}")


def build_parser():
    parser = argparse.ArgumentParser(
        description="家庭维修预算与实际支出追踪器",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
环境变量:
  REPAIR_TRACKER_DB    指定 SQLite 数据库文件路径（默认: 当前目录 repair_tracker.db）

示例:
  python main.py init
  python main.py create --name "厨房水管维修" --room 厨房 --budget 500
  python main.py list --room 厨房
  python main.py pay 1 --amount 200 --notes "首付"
  python main.py summary --year 2026
  python main.py report
  python main.py export repair_data.csv
        """,
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_init = sub.add_parser("init", help="初始化数据库")
    p_init.set_defaults(func=cmd_init)

    p_create = sub.add_parser("create", help="创建维修项目")
    p_create.add_argument("--name", required=True, help="项目名称")
    p_create.add_argument("--room", required=True, help="房间")
    p_create.add_argument("--budget", type=float, default=0, help="预算金额")
    p_create.add_argument("--quote", type=float, default=None, help="供应商报价")
    p_create.add_argument("--actual", type=float, default=0, help="实际支出")
    p_create.add_argument("--status", default="pending", choices=list(services.VALID_STATUSES),
                          help="项目状态 (pending/in_progress/completed)")
    p_create.add_argument("--payment", default="unpaid", choices=list(services.VALID_PAYMENT_STATUSES),
                          help="付款状态 (unpaid/partial/paid)")
    p_create.add_argument("--notes", default=None, help="备注")
    p_create.set_defaults(func=cmd_create)

    p_list = sub.add_parser("list", help="列出项目（支持筛选）")
    p_list.add_argument("--room", default=None, help="按房间筛选")
    p_list.add_argument("--status", default=None, choices=list(services.VALID_STATUSES), help="按项目状态筛选")
    p_list.add_argument("--payment", default=None, choices=list(services.VALID_PAYMENT_STATUSES),
                        help="按付款状态筛选")
    p_list.add_argument("--over-budget", action="store_true", default=None, help="仅显示超预算项目")
    p_list.add_argument("--under-budget", action="store_true", default=None, help="仅显示未超预算项目")
    p_list.add_argument("-v", "--verbose", action="store_true", help="显示详细信息")
    p_list.set_defaults(func=cmd_list)

    p_show = sub.add_parser("show", help="查看单个项目详情")
    p_show.add_argument("id", type=int, help="项目 ID")
    p_show.set_defaults(func=cmd_show)

    p_update = sub.add_parser("update", help="更新项目信息")
    p_update.add_argument("id", type=int, help="项目 ID")
    p_update.add_argument("--name", default=None, help="项目名称")
    p_update.add_argument("--room", default=None, help="房间")
    p_update.add_argument("--budget", type=float, default=None, help="预算金额")
    p_update.add_argument("--quote", type=float, default=None, help="供应商报价")
    p_update.add_argument("--actual", type=float, default=None, help="实际支出")
    p_update.add_argument("--status", default=None, choices=list(services.VALID_STATUSES), help="项目状态")
    p_update.add_argument("--payment", default=None, choices=list(services.VALID_PAYMENT_STATUSES), help="付款状态")
    p_update.add_argument("--notes", default=None, help="备注")
    p_update.set_defaults(func=cmd_update)

    p_delete = sub.add_parser("delete", help="删除项目")
    p_delete.add_argument("id", type=int, help="项目 ID")
    p_delete.set_defaults(func=cmd_delete)

    p_pay = sub.add_parser("pay", help="记录一笔付款")
    p_pay.add_argument("id", type=int, help="项目 ID")
    p_pay.add_argument("--amount", type=float, required=True, help="付款金额")
    p_pay.add_argument("--notes", default=None, help="备注")
    p_pay.set_defaults(func=cmd_pay)

    p_summary = sub.add_parser("summary", help="月度支出汇总")
    p_summary.add_argument("--year", type=int, default=datetime.now().year, help="年份（默认当前年）")
    p_summary.set_defaults(func=cmd_summary)

    p_report = sub.add_parser("report", help="超预算报告")
    p_report.set_defaults(func=cmd_report)

    p_export = sub.add_parser("export", help="导出 CSV")
    p_export.add_argument("output", help="输出 CSV 文件路径")
    p_export.set_defaults(func=cmd_export)

    p_rooms = sub.add_parser("rooms", help="列出所有房间")
    p_rooms.set_defaults(func=cmd_rooms)

    p_recalc = sub.add_parser("recalculate", help="根据付款明细重算实际支出和付款状态")
    p_recalc.add_argument("--id", type=int, default=None, help="指定项目 ID（不指定则重算全部）")
    p_recalc.set_defaults(func=cmd_recalculate)

    return parser


def main():
    parser = build_parser()
    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
