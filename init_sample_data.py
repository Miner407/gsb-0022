import os
import sys

import db
import services


SAMPLE_PROJECTS = [
    {
        "name": "厨房水管更换",
        "room": "厨房",
        "budget": 1500,
        "supplier_quote": 1800,
        "actual_cost": 1950,
        "status": "completed",
        "payment_status": "paid",
        "notes": "主水管老化漏水，全部更换为 PPR 管",
    },
    {
        "name": "卫生间防水重做",
        "room": "卫生间",
        "budget": 3000,
        "supplier_quote": 2800,
        "actual_cost": 2800,
        "status": "completed",
        "payment_status": "paid",
        "notes": "淋浴区防水，使用 JS 防水涂料三遍",
    },
    {
        "name": "客厅墙面刷漆",
        "room": "客厅",
        "budget": 2500,
        "supplier_quote": 2200,
        "actual_cost": 1200,
        "status": "in_progress",
        "payment_status": "partial",
        "notes": "立邦五合一乳胶漆，已付首期",
    },
    {
        "name": "卧室空调移机",
        "room": "主卧",
        "budget": 500,
        "supplier_quote": 450,
        "actual_cost": 0,
        "status": "pending",
        "payment_status": "unpaid",
        "notes": "从主卧移到次卧，需要加长铜管",
    },
    {
        "name": "阳台封窗",
        "room": "阳台",
        "budget": 8000,
        "supplier_quote": 9500,
        "actual_cost": 9500,
        "status": "completed",
        "payment_status": "paid",
        "notes": "断桥铝合金双层中空玻璃，超预算 1500",
    },
    {
        "name": "玄关鞋柜定制",
        "room": "玄关",
        "budget": 4000,
        "supplier_quote": 4200,
        "actual_cost": 2000,
        "status": "in_progress",
        "payment_status": "partial",
        "notes": "E0 级板材，已付 50% 定金",
    },
    {
        "name": "餐厅灯具更换",
        "room": "餐厅",
        "budget": 800,
        "supplier_quote": None,
        "actual_cost": 0,
        "status": "pending",
        "payment_status": "unpaid",
        "notes": "更换为 LED 吊灯",
    },
]


SAMPLE_PAYMENTS = {
    "厨房水管更换": [
        (800, "材料首付"),
        (1150, "完工尾款"),
    ],
    "卫生间防水重做": [
        (1400, "首付款 50%"),
        (1400, "闭水试验通过后付款"),
    ],
    "客厅墙面刷漆": [
        (1200, "材料款及人工费首付"),
    ],
    "阳台封窗": [
        (3000, "定金"),
        (6500, "安装验收后付清"),
    ],
    "玄关鞋柜定制": [
        (2000, "50% 定金"),
    ],
}


def init_sample_data(clear_existing: bool = False):
    db.init_db()

    if clear_existing:
        with db.get_connection() as conn:
            conn.execute("DELETE FROM payments")
            conn.execute("DELETE FROM repair_projects")

    existing = services.list_projects()
    if existing:
        print(f"数据库中已存在 {len(existing)} 个项目。使用 --clear 可清空后重建。")
        return

    project_ids = {}
    for proj in SAMPLE_PROJECTS:
        pid = services.create_project(**proj)
        project_ids[proj["name"]] = pid
        print(f"  [创建] #{pid} {proj['name']} - {proj['room']}")

    for proj_name, payments in SAMPLE_PAYMENTS.items():
        pid = project_ids.get(proj_name)
        if pid:
            for amount, notes in payments:
                services.add_payment(pid, amount, notes)

    print(f"\n示例数据已初始化完成！共 {len(SAMPLE_PROJECTS)} 个项目。")
    print(f"数据库路径: {db.get_db_path()}")


def main():
    clear = "--clear" in sys.argv
    init_sample_data(clear_existing=clear)


if __name__ == "__main__":
    main()
