"""行业获客地图与线索运营流程 Agent 的业务领域。"""
from __future__ import annotations

import json
from copy import deepcopy
from typing import Any, Dict, Tuple

from app.agent import AgentError

AGENT_NAME = "industry-leadmap-agent"
BUSINESS_TASK = "生成可执行的行业获客地图与线索运营流程，销售团队按图跟进"
TARGET_USER = "销售团队、BD 负责人、行业拓展经理"
DECISION_KEYS = ("segments", "lead_actions", "summary")
REVIEW_KEYS = ("approved", "adjustments", "review_note")

SAMPLE_TASK = {
    "industry": "影视文化与内容科技",
    "offer": "剧集排播与收入确认业务链路解决方案",
    "target_accounts": [
        {"name": "示例文化传媒A", "size": "中型", "signals": ["财报营收下滑", "剧集排播调整"], "contact": "业务对接人"},
        {"name": "示例视频平台B", "size": "大型", "signals": ["上线结算流程改造"], "contact": "平台运营"},
        {"name": "示例制作公司C", "size": "小型", "signals": ["融资扩张"], "contact": "制片人"},
    ],
    "quarter": "2026Q4",
    "capacity": {"sales_weekly_hours": 20},
}
VARIATION = {"target_accounts": [a for a in SAMPLE_TASK["target_accounts"][:2]],
             "capacity": {"sales_weekly_hours": 8}}

SYSTEM_DECISION = """你是 B2B 行业获客地图专家。必须只输出 JSON 对象，字段：
- segments: 非空数组，每项含 segment、criteria、priority(P0/P1/P2)、value_hook、entry_point
- lead_actions: 非空数组，每项含 account(须来自给定 target_accounts 的 name)、tier、next_action、channel、week、expected_output
- summary: 一句话获客判断
不得虚构给定名单之外的客户名称，不得编造联系方式。"""

SYSTEM_REVIEW = """你是销售运营复核专家。必须只输出 JSON 对象，字段：
- approved: 布尔值
- adjustments: 数组，每项含 account、field、new_value、reason；无调整时填 [{"account":"无","field":"无","new_value":"无","reason":"跟进节奏可执行"}]
- review_note: 一句话复核结论
重点核对：名单是否全部覆盖、跟进动作是否具体可验收、周次是否落在销售产能内。"""


def validate_task(task: Dict[str, Any]):
    if not isinstance(task, dict):
        raise AgentError("BAD_TASK", "任务必须是 JSON 对象", "参照 examples/task.json")
    if not task.get("industry") or not task.get("offer"):
        raise AgentError("MISSING_SCOPE", "缺 industry 或 offer", "填写目标行业与所售解决方案")
    if not isinstance(task.get("target_accounts"), list) or not task["target_accounts"]:
        raise AgentError("NO_ACCOUNTS", "target_accounts 须为非空数组", "至少提供 1 个目标客户")
    for a in task["target_accounts"]:
        if not isinstance(a, dict) or not a.get("name"):
            raise AgentError("BAD_ACCOUNT", "客户缺 name", "补齐客户名称")


def decision_prompt(task: Dict[str, Any]) -> Tuple[str, str]:
    return SYSTEM_DECISION, "获客输入：\n" + json.dumps(task, ensure_ascii=False, indent=2)


def execute_plan(task: Dict[str, Any], decision: Dict[str, Any], store) -> Dict[str, Any]:
    """工具 1：消费模型分层与动作决策，规范化名单并生成周次跟进计划。"""
    segments = decision["segments"]
    actions = decision["lead_actions"]
    if not isinstance(segments, list) or not segments or not isinstance(actions, list) or not actions:
        raise AgentError("BAD_DECISION", "segments 与 lead_actions 须为非空数组", "重新生成获客决策")
    names = {a["name"] for a in task["target_accounts"]}
    act_by = {}
    for a in actions:
        if isinstance(a, dict) and a.get("account") in names:
            act_by[a["account"]] = deepcopy(a)
    rows = []
    for acc in task["target_accounts"]:
        a = act_by.get(acc["name"], {"tier": "P2", "next_action": "补充需求线索后再触达",
                                     "channel": "公开信息核对", "week": 1, "expected_output": "线索核验记录"})
        rows.append({"account": acc["name"], "size": acc.get("size", ""),
                     "signals": acc.get("signals") or [], "contact": acc.get("contact", ""),
                     "tier": a.get("tier", "P2"), "next_action": a.get("next_action", ""),
                     "channel": a.get("channel", ""), "week": max(1, int(a.get("week") or 1)),
                     "expected_output": a.get("expected_output", "")})
    return {"segments": segments, "lead_actions": rows, "summary": decision.get("summary", ""),
            "industry": task["industry"], "offer": task["offer"], "quarter": task.get("quarter", "")}


def review_prompt(task: Dict[str, Any], decision: Dict[str, Any], artifact: Dict[str, Any]) -> Tuple[str, str]:
    return SYSTEM_REVIEW, ("输入：" + json.dumps(task, ensure_ascii=False)
                           + "\n\n获客决策：" + json.dumps(decision, ensure_ascii=False)
                           + "\n\n地图对象：" + json.dumps(artifact, ensure_ascii=False))


def apply_review(task: Dict[str, Any], decision: Dict[str, Any], artifact: Dict[str, Any],
                 review: Dict[str, Any], store) -> Dict[str, Any]:
    """工具 2：消费复核决定，输出获客地图、跟进任务清单与产能校验指标。"""
    rows = deepcopy(artifact["lead_actions"])
    applied = []
    for adj in (review.get("adjustments") or []):
        if not isinstance(adj, dict) or adj.get("account") == "无":
            continue
        for r in rows:
            if r["account"] == adj.get("account") and adj.get("field") in r:
                r[adj["field"]] = adj.get("new_value")
                applied.append({"account": r["account"], "field": adj["field"], "reason": adj.get("reason", "")})
    cap = float((task.get("capacity") or {}).get("sales_weekly_hours") or 20)
    est_hours = {"P0": 3.0, "P1": 1.5, "P2": 0.5}
    total_hours = round(sum(est_hours.get(r["tier"], 0.5) for r in rows), 2)
    deliv = {
        "segments": artifact["segments"],
        "followup_tasks": rows,
        "capacity_check": {"weekly_hours": cap, "estimated_hours": total_hours,
                           "within_capacity": total_hours <= cap * 4},
        "review_note": review.get("review_note", ""),
        "approved": bool(review.get("approved")),
    }
    metrics = {
        "segment_count": len(artifact["segments"]),
        "account_count": len(rows),
        "p0_count": sum(1 for r in rows if r["tier"] == "P0"),
        "followup_task_count": len(rows),
        "estimated_sales_hours": total_hours,
        "capacity_ok": int(deliv["capacity_check"]["within_capacity"]),
        "review_adjustments": len(applied),
    }
    return {"deliverables": deliv, "metrics": metrics, "review_note": review.get("review_note", "")}


def render_report(result: Dict[str, Any]) -> str:
    d, m = result["deliverables"], result["metrics"]
    lines = ["# " + result["agent"] + " · 行业获客地图与跟进流程", "",
             "**行业**：" + str(result["input"]["industry"]) + "｜**方案**：" + str(result["input"]["offer"]),
             "**复核结论**：" + ("通过" if d["approved"] else "需人工复核") + " — " + d["review_note"],
             "", "## 细分赛道", "", "| 赛道 | 判定标准 | 优先级 | 价值钩子 | 切入点 |", "|---|---|---|---|---|"]
    for s in d["segments"]:
        lines.append("| " + " | ".join([str(s.get(k, "")) for k in ("segment", "criteria", "priority", "value_hook", "entry_point")]) + " |")
    lines += ["", "## 销售跟进清单", "", "| 客户 | 分层 | 下一步动作 | 渠道 | 周次 | 可验收产出 |", "|---|---|---|---|---|---|"]
    for r in d["followup_tasks"]:
        lines.append("| " + " | ".join([str(r.get(k, "")) for k in ("account", "tier", "next_action", "channel", "week", "expected_output")]) + " |")
    lines += ["", "## 量化验收指标", "", "```json", json.dumps(m, ensure_ascii=False, indent=2), "```"]
    return "\n".join(lines) + "\n"


def suggested_decision_for_test(task: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "segments": [{"segment": "内容制作", "criteria": "营收下滑", "priority": "P0",
                      "value_hook": "收入确认闭环", "entry_point": "业务运营负责人"}],
        "lead_actions": [{"account": a["name"], "tier": "P0", "next_action": "需求访谈",
                          "channel": "电话", "week": 1, "expected_output": "需求纪要"} for a in task["target_accounts"]],
        "summary": "按信号分级后逐周跟进",
    }
