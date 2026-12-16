"""Fail-closed routing and publication checks for evidence verification."""


class EvidenceGateError(RuntimeError):
    """Evidence is incomplete or has not been approved."""


def require_approved_evidence(state):
    """Require complete and successful evidence verification."""
    verdict = state.get("evidence_verdict")
    findings = state.get("evidence_findings")
    checked = state.get("evidence_checked")

    if verdict != "pass":
        raise EvidenceGateError(
            "Evidence Verifier 未通过，禁止发布"
        )

    if not isinstance(findings, list) or not findings:
        raise EvidenceGateError("没有有效证据审核记录")

    if (
        not isinstance(checked, int)
        or isinstance(checked, bool)
        or checked != len(findings)
    ):
        raise EvidenceGateError("证据审核数量不一致")

    for item in findings:
        if not isinstance(item, dict):
            raise EvidenceGateError("证据记录格式错误")

        if item.get("status") != "supported":
            raise EvidenceGateError("存在未获支持的事实")

        if not item.get("evidence_quote"):
            raise EvidenceGateError("缺少证据原文摘录")

        if not item.get("evidence_url"):
            raise EvidenceGateError("缺少来源 URL")

    return True


def make_evidence_update(state, result):
    """Convert verification results to LangGraph state updates."""
    if not isinstance(result, dict):
        raise EvidenceGateError("证据验证结果格式错误")

    verdict = result.get("evidence_verdict")
    findings = result.get("evidence_findings")
    checked = result.get("evidence_checked")

    if verdict not in ("pass", "needs_revision"):
        raise EvidenceGateError("证据验证 verdict 不合法")

    if (
        not isinstance(findings, list)
        or not findings
        or not isinstance(checked, int)
        or isinstance(checked, bool)
        or checked != len(findings)
    ):
        raise EvidenceGateError("证据验证结果不完整")

    if verdict == "pass":
        require_approved_evidence(result)
        return {
            **result,
            "fact_check_notes": None,
        }

    problems = []
    for item in findings:
        if not isinstance(item, dict):
            raise EvidenceGateError("证据记录格式错误")

        if item.get("status") != "supported":
            problems.append(
                "事实：" + str(item.get("claim", "")) + "\n"
                "原因：" + str(item.get("reason", "")) + "\n"
                "来源：" + str(item.get("evidence_url") or "无")
            )

    if not problems:
        problems = ["证据审核未通过，请重新核查全部来源。"]

    count = state.get("fact_check_revision_count", 0)

    if not isinstance(count, int) or count < 0:
        raise EvidenceGateError("修订次数状态不合法")

    return {
        **result,
        "fact_check_notes": (
            "Evidence Verifier 未通过，请修改：\\n"
            "必须区分来源中的最佳实践建议与实际运行保证。"
            "例如，'建议保持路由函数纯净'不能推导出"
            "'修改状态一定会被忽略'。\\n"
            "无法由来源原文直接支持的断言，请删除或弱化；"
            "不要在修订时引入新的未经核验的技术结论。\\n"
            "逐条处理以下问题：\\n"
            + "\n\n".join(problems)
        ),
        "fact_check_revision_count": count + 1,
    }
