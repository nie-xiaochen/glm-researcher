"""Structured, fail-closed validation for LLM fact audits."""

import json


class FactAuditError(RuntimeError):
    """An audit is missing, malformed, or cannot be approved."""


VALID_STATUSES = {
    "supported",
    "unsupported",
    "contradicted",
    "insufficient_evidence",
}


def validate_audit(response, research_context):
    """Validate an LLM-produced fact audit.

    A URL appearing in the input is NOT proof that it supports
    a claim. Independent source verification is a later step.
    """
    if isinstance(response, str):
        text = response.strip()
        if text.startswith("```"):
            lines = text.splitlines()
            if len(lines) >= 3 and lines[-1].strip() == "```":
                text = "\n".join(lines[1:-1]).strip()
        try:
            response = json.loads(text)
        except (ValueError, TypeError) as exc:
            raise FactAuditError(
                "模型未返回有效 JSON，禁止发布"
            ) from exc

    if not isinstance(response, dict):
        raise FactAuditError(
            "事实审核结果不是 JSON 对象，禁止发布"
        )

    verdict = response.get("verdict")
    findings = response.get("findings")
    count = response.get("claims_checked")

    if verdict not in ("pass", "needs_revision"):
        raise FactAuditError("verdict 字段不合法")

    if not isinstance(findings, list) or not findings:
        raise FactAuditError("缺少逐条事实审核结果")

    if not isinstance(count, int) or isinstance(count, bool):
        raise FactAuditError("claims_checked 必须是整数")

    if count != len(findings):
        raise FactAuditError(
            "claims_checked 与 findings 数量不一致"
        )

    cleaned = []

    for index, item in enumerate(findings, 1):
        if not isinstance(item, dict):
            raise FactAuditError(
                f"第 {index} 条审核记录不是对象"
            )

        claim = item.get("claim")
        status = item.get("status")
        reason = item.get("reason")
        url = item.get("evidence_url")

        if not isinstance(claim, str) or not claim.strip():
            raise FactAuditError(
                f"第 {index} 条缺少 claim"
            )

        if status not in VALID_STATUSES:
            raise FactAuditError(
                f"第 {index} 条 status 不合法"
            )

        if not isinstance(reason, str) or not reason.strip():
            raise FactAuditError(
                f"第 {index} 条缺少 reason"
            )

        if url is not None and not isinstance(url, str):
            raise FactAuditError(
                f"第 {index} 条 evidence_url 类型不合法"
            )

        # 最低限度的引用检查：防止模型引用输入中
        # 根本不存在的 URL。此操作不代表证据已核实。
        if status == "supported":
            if (
                not url
                or not url.startswith(("https://", "http://"))
                or url not in research_context
            ):
                status = "insufficient_evidence"
                reason = (
                    reason.strip()
                    + "；缺少输入资料中可追溯的来源 URL"
                )
                url = None

        cleaned.append({
            "claim": claim.strip(),
            "status": status,
            "reason": reason.strip(),
            "evidence_url": url,
        })

    if any(
        item["status"] != "supported"
        for item in cleaned
    ):
        verdict = "needs_revision"

    return {
        "verdict": verdict,
        "claims_checked": len(cleaned),
        "findings": cleaned,
    }


def audit_to_revision_notes(audit):
    """Convert structured results to the original Writer interface."""
    if audit["verdict"] == "pass":
        return "None"

    lines = ["事实审核未通过，请优先修订以下问题："]

    problems = [
        item for item in audit["findings"]
        if item["status"] != "supported"
    ]

    if not problems:
        lines.append(
            "模型要求修订，请重新核对结论与来源证据。"
        )

    for index, item in enumerate(problems, 1):
        lines.append(
            f"{index}. 事实：{item['claim']}\n"
            f"   状态：{item['status']}\n"
            f"   原因：{item['reason']}\n"
            f"   来源：{item['evidence_url'] or '未提供'}"
        )

    return "\n".join(lines)


def require_approved_audit(state):
    """Block publication when the final audit has not passed."""
    audit = state.get("fact_check_audit")

    if (
        not isinstance(audit, dict)
        or audit.get("verdict") != "pass"
        or state.get("fact_check_notes") is not None
    ):
        raise FactAuditError(
            "最终事实审核未通过，已阻止报告发布"
        )
