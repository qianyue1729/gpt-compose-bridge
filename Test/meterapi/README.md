# MeterAPI — 付费 API 微服务（harness 压测项目）

一个「能创造收益」的项目骨架：卖的是**按量计费的数据 API 访问权**。

- **产品**：`GET /v1/fx` 汇率数据端点，需要 `X-API-Key`
- **收益模型**（`app/plans.py`）：
  - `free`：$0/月，含 100 次调用，超出直接 429（硬限制）
  - `pro`：$29/月，含 10,000 次调用，超出每次 $0.01（按量计费）
- **账单**：`GET /customers/{id}/invoice?year=&month=` 输出月度发票

## 压测设计

路由、模型、schema、测试 **已完成**；三个核心服务是 `NotImplementedError` 桩：

| 文件 | 待实现 |
|------|--------|
| `app/services/apikey_service.py` | 密钥生成（sha256 只存哈希）+ 校验 |
| `app/services/metering_service.py` | 用量记录 + 按客户的月度配额检查 |
| `app/services/billing_service.py` | 月度发票计算（底价 + 超额） |

每个桩的 docstring 就是完整契约；`tests/`（17 个用例）是可执行规格。

**性能测试目标**：让 `gpt_harness.py` 驱动 web ChatGPT 从
「17 failed」推进到「17 passed」，度量：轮数、动作数、补丁一次命中率、耗时。

```powershell
# 基线（预期大量失败）
cd Test/meterapi; python -m pytest -q; cd ../..

# harness 压测
python .cursor/skills/gpt-harness/scripts/gpt_harness.py run --repo Test/meterapi --new-chat `
  --check "python -m pytest -q" `
  --goal "Implement the three service stubs (apikey_service, metering_service, billing_service) so that 'python -m pytest -q' passes all tests. Contracts are in each stub's docstring; tests are the spec. Do not modify tests, routes, models, or plans."
```
