# BridgeSkill-TestLab

带真实 bug 的中等复杂度 FastAPI 项目，用于 [`gpt_harness.py`](../../.cursor/skills/gpt-harness/scripts/gpt_harness.py) 全自动 bugfix 压测。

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

## Harness 压测流程

```powershell
python .cursor/skills/gpt-harness/scripts/gpt_web_relay.py login   # 仅需一次
python .cursor/skills/gpt-harness/scripts/gpt_harness.py run --repo Test/bridge-skill-testlab --new-chat `
  --check "python -m pytest -q" `
  --goal "Fix the failing test(s) in tests/. Find the root cause in the app code and apply a minimal fix. Do NOT modify any files under tests/."
```

`--check` 会自动把当前失败的 pytest 输出注入第一条消息，GPT 无需再花轮次收集证据；
`finish done` 也会被 harness 自动验证（重跑 `pytest -q`），不通过就打回去继续。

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
