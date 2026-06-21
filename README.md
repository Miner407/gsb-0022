# gsb-0022 家庭维修预算与实际支出追踪器

使用 Python + SQLite 实现的命令行工具，用于记录家庭维修项目，管理预算、供应商报价、实际支出、付款状态，支持按房间、项目状态筛选，生成月度支出汇总和超预算报告，可导出 CSV。

## 环境要求

- Python >= 3.8
- 仅使用 Python 标准库，无需额外安装第三方依赖

## 快速开始

### 1. 初始化数据库

```bash
python main.py init
```

### 2. 初始化示例数据

```bash
python init_sample_data.py
# 如需清空已有数据后重建：
python init_sample_data.py --clear
```

### 3. 运行功能验证脚本

```bash
python test_verification.py
```

## 命令总览

| 命令 | 说明 |
|--------|------|
| `init` | 初始化数据库（创建表结构） |
| `create` | 创建维修项目 |
| `list` | 列出项目（支持筛选） |
| `show <id>` | 查看单个项目详情及付款记录 |
| `update <id>` | 更新项目信息 |
| `delete <id>` | 删除项目（级联删除付款记录） |
| `pay <id>` | 记录一笔付款 |
| `summary` | 月度支出汇总 |
| `report` | 超预算报告 |
| `export <path>` | 导出 CSV |
| `rooms` | 列出所有房间 |
| `recalculate` | 根据付款明细重算实际支出和付款状态 |
| `recalculate --id <id>` | 重算指定项目 |

## 命令详解

### 创建项目

```bash
python main.py create \
  --name "厨房水管维修" \
  --room 厨房 \
  --budget 500 \
  --quote 600 \
  --status pending \
  --payment unpaid \
  --notes "备注信息"
```

参数：
- `--name` 项目名称（必填）
- `--room` 房间（必填）
- `--budget` 预算金额（默认 0）
- `--quote` 供应商报价（可选）
- `--actual` 初始实际支出（默认 0，不建议手动设置，建议通过 `pay` 累加）
- `--status` 项目状态：`pending` / `in_progress` / `completed`
- `--payment` 付款状态：`unpaid` / `partial` / `paid`
- `--notes` 备注（可选）

### 记录付款

```bash
python main.py pay 1 --amount 200 --notes "首付 50%"
```

每次付款会自动累加 `actual_cost` 并根据预算比例更新付款状态。

### 重算实际支出（新增）

如果手动修改了数据库或怀疑数据不一致时，可通过付款明细重新计算所有项目的 `actual_cost` 和 `payment_status`：

```bash
# 重算全部项目
python main.py recalculate

# 重算指定项目
python main.py recalculate --id 3
```

输出包含修正前后的实际支出、差额和付款状态变更，便于审计。

### 列出项目

```bash
# 列出全部
python main.py list

# 按房间筛选
python main.py list --room 厨房

# 仅显示超预算项目
python main.py list --over-budget

# 按状态筛选
python main.py list --status in_progress

# 按付款状态筛选
python main.py list --payment partial
```

### 查看项目详情

```bash
python main.py show 1
```

### 月度汇总

```bash
# 当前年度汇总（默认当前年）
python main.py summary

# 指定年份
python main.py summary --year 2025
```

### 超预算报告

```bash
python main.py report
```

按超出金额降序排列。

### 导出 CSV

```bash
python main.py export repair_data_20260621.csv
```

导出的 CSV 文件默认使用 UTF-8 BOM 编码，可用 Excel 直接打开。建议将导出文件放在项目目录或自定义位置。

### 房间列表

```bash
python main.py rooms
```

## 环境变量

### 数据库路径

通过环境变量 `REPAIR_TRACKER_DB` 可自定义 SQLite 数据库文件位置：

**Windows (PowerShell)：
```powershell
$env:REPAIR_TRACKER_DB = "D:\data\repair.db"
python main.py init
```

**Windows (CMD)：
```cmd
set REPAIR_TRACKER_DB=D:\data\repair.db
```

**Linux / macOS：
```bash
export REPAIR_TRACKER_DB=/data/repair.db
```

未设置时默认使用当前目录下的 `repair_tracker.db`。

## 统计口径说明

1. **实际支出来源：项目的 `actual_cost` 严格等于该项目所有付款记录金额的合计。初始化示例数据时，项目创建时 `actual_cost` 统一为 0，后续通过 `pay` 或 `recalculate` 保证一致。

2. **超预算判断：`budget > 0` 且 `actual_cost > budget` 才算超预算；预算为 0 的项目不计入超预算报告。

3. **付款状态：**
   - 付款合计 = 0 → `unpaid`
   - 0 < 付款合计 < 预算 → `partial`
   - 付款合计 ≥ 预算（预算 > 0） → `paid`（即使超预算也标记 `paid`）

4. **月度汇总：** 按项目创建时间分组，统计每月项目数、预算合计、实际支出合计和超预算项目数。

## 验证脚本

```bash
python test_verification.py
```

验证脚本覆盖以下场景：

1. 数据库初始化与环境变量
2. 项目 CRUD（新增、修改、删除、筛选）
3. 超预算判断（预算内、超预算、零预算）
4. 付款状态流转（unpaid → partial → paid）
5. 按房间/状态/付款状态/超预算筛选
6. 超预算报告排序
7. 月度支出汇总
8. CSV 导出
9. 付款记录持久化
10. 重算实际支出与付款状态
11. **新增：示例数据一致性检查
    - 项目详情实际支出 vs 付款明细合计
    - 超预算报告排序
    - 月度汇总总额 vs 项目详情合计
    - 超预算报告数据 vs 项目详情数据
    - 付款状态正确性

## 文件结构

```
.
├── main.py                # 命令行入口与参数解析
├── db.py                # SQLite 连接与表结构
├── services.py          # 业务逻辑层（项目、付款、汇总、导出、重算）
├── init_sample_data.py   # 示例数据初始化
├── test_verification.py # 功能验证脚本
├── requirements.txt     # 依赖清单（无第三方依赖）
├── README.md          # 本文件
└── .gitignore       # Git 忽略规则
```

## CSV 导出位置

CSV 导出位置由 `export` 命令的参数决定，建议使用日期命名如 `exports/repair_20260621.csv`，导出目录可自行创建（无需与脚本会自动生成父级目录不存在时需要用户创建父级目录。

## 已知限制

1. **数据库锁：SQLite 单写多读，并发写入可能出现 `database is locked`，适合单用户本地使用场景。

2. **时间精度：** 时间存储为本地时区文本（`YYYY-MM-DD HH:MM:SS），不支持时区转换。

3. **金额精度：** 使用 Python `float` 存储金额，未使用 `Decimal`，极端场景下可能出现浮点舍入误差，金额建议记录明细。

4. **无权限/角色：单机工具无用户认证与权限控制，所有操作无审计日志。

5. **无 UI：纯命令行界面。

6. **无删除确认：`delete` 命令会立即删除项目及级联付款记录，操作前请确认。

7. **无数据迁移：** 表结构变更需手动执行 SQL 迁移。无自动迁移机制。

8. **跨平台编码：** Windows 控制台默认 GBK，脚本已切换 UTF-8 输出。如遇乱码请将终端手动切至 UTF-8 代码页（`chcp 65001`。

9. **示例数据创建日期：所有示例项目的 `created_at` 为初始化脚本运行时间，跨年度运行测试需要注意 `summary --year` 参数。
