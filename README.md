# industry-leadmap-agent

> 行业获客地图与线索运营流程 · 企业服务与获客 Agent 套件

**业务任务**：生成可执行的行业获客地图与线索运营流程，销售团队按图跟进

**目标用户**：销售团队、BD 负责人、行业拓展经理

**一句话能力**：生成细分赛道、客户分层、按周跟进动作与销售产能校验

## 正式入口（两条，均为真实模型路径）

1. **命令行**
   ```bash
   pip install -r requirements.txt      # 仅标准库，可跳过
   cp .env.example .env
   # 编辑 .env 填入 OPENAI_BASE_URL / OPENAI_API_KEY / OPENAI_MODEL
   python -m app run --input examples/task.json --out output/run
   ```
2. **HTTP API**
   ```bash
   python -m app serve --host 127.0.0.1 --port 8000
   curl -X POST http://127.0.0.1:8000/tasks -H "Content-Type: application/json" -d @examples/task.json
   curl http://127.0.0.1:8000/tasks/<task_id>           # 查看状态
   curl http://127.0.0.1:8000/tasks/<task_id>/result    # 取回可验收结果
   ```

## 执行链（对应 Agent2048 L3 第 1–4 项）

| 步骤 | 实现 | 证据位置 |
|---|---|---|
| 1. 真实模型作出影响执行的业务判断 | `app/agent.py` → `OpenAICompatClient.chat_json`，`app/domain.py` → `decision_prompt` | `output/run/state.json`（`model_decision`） |
| 2. 工具消费模型决策并改变业务对象 | `app/domain.py` → `execute_plan` | `state.json`（`tool_execution`）、`artifact` |
| 3. 真实模型复核业务对象给出修订决定 | `app/domain.py` → `review_prompt` | `state.json`（`model_review`） |
| 4. 工具按复核决定落地产物与量化指标 | `app/domain.py` → `apply_review` / `render_report` | `result.json`、`metrics.json`、`report.md` |

**正式路径不使用模拟模型、固定返回或预制答复**；模型调用失败、决策缺字段、输入不合法时明确报错停止并记录修复建议，不会伪成功。

## 输入与输出

- 输入样例：`examples/task.json`
- 可验收产物：`output/run/result.json`、`output/run/report.md`、`output/run/metrics.json`
- 状态机：`output/run/state.json`（每步提交，可查询与复现）

## 验收（三组用例：正常 / 变化 / 异常）

```bash
python acceptance/run_acceptance.py
python -m unittest discover -s tests -v
```

验收脚本要求真实模型配置；未配置时明确以退出码 2 阻塞，不伪造通过。执行后生成 `output/acceptance/result.json` 与 `report.md`。

## 量化业务指标

赛道数、目标客户覆盖率、P0 线索数、预估工时与产能达标。指标定义在 `app/domain.py` 的 `apply_review`，每次运行写入 `metrics.json`，可按正整数样本量统计。

## 模型配置

通过环境变量或 `.env` 配置任意 OpenAI 兼容服务：

- `OPENAI_BASE_URL`：例如 `https://api.openai.com/v1`、`https://api.deepseek.com/v1`、本地 vLLM 地址
- `OPENAI_API_KEY`：真实密钥
- `OPENAI_MODEL`：模型名

## 文档与 L3 证据状态

- `docs/业务价值与验收指标.md`：5a–5c 与量化验收口径
- `docs/运行证据模板.md`：运行原件留档模板（**未执行不填写成功**）
- `evidence/`：待真实模型实测后放入运行原件

**当前证据状态**：技术链与材料齐备，属 **L3 候选（待实测）**。正式 L3 准入还需：① 真实模型实测原件与反向复核；② 5d 市场认可（同一仓库 ≥1000 Stars 且 ≥100 Forks，或 ≥3 家独立组织实际采用，或近 30 天 ≥100 活跃用户 / ≥1000 有效下载）。发布本身不等于通过 L3。

## 许可

MIT，见 `LICENSE`。
