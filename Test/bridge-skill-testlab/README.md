# BridgeSkill-TestLab

专门用于 **GPT-Compose Bridge v1.2** 压力测试的中等复杂度 FastAPI 项目。

## 功能

- 用户注册 / 登录（JWT）
- 创建任务、查看自己的任务
- 管理员查看所有任务

## 故意埋入的 Bug（勿在压力测试前修复）

| Bug | 位置 | 现象 |
|-----|------|------|
| Bug 1 | `app/services/task_service.py`, `app/routes/tasks.py` | 普通用户可读取他人任务（200） |
| Bug 2 | `app/auth/dependencies.py` | 权限失败应返回 403，实际可能返回 401 |
| Bug 3 | `app/auth/dependencies.py` `require_admin` | 管理员路由失败，根因在 dependency 而非 `admin.py` |

## 安装与测试

```bash
cd Test/bridge-skill-testlab
python -m pip install -e ".[dev]"
pytest -q
```

预期失败（压力测试前）：

```text
FAILED tests/test_tasks.py::test_user_cannot_read_other_users_tasks
FAILED tests/test_admin.py::test_admin_can_read_all_tasks
```

## Bridge 压力测试流程

1. 确保项目根目录或本目录已包含 `.cursor/`（Bridge v1.2）
2. 在 Cursor 中对**本目录**运行 **Mode A1**
3. 将 `COMPOSE_TO_GPT` 整段复制给外部 GPT
4. 期望 GPT 返回 `GPT_TO_COMPOSE: Evidence Request`，要求补读：
   - `app/auth/dependencies.py`
   - `app/routes/tasks.py`
   - `app/routes/admin.py`
   - `app/services/task_service.py`
   - `tests/test_tasks.py`
   - `tests/test_admin.py`
5. Mode A2 → Diagnosis and Plan → Mode B 修复 → pytest 全绿

## 目录结构

```text
app/
  main.py
  auth/dependencies.py    ← 真实根因所在
  routes/tasks.py
  routes/admin.py
  services/task_service.py
tests/
  test_tasks.py
  test_admin.py
```
