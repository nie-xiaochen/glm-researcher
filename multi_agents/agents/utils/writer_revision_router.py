"""V1.1.9: fail-closed Writer revision adapter."""

from .claim_locator import ClaimLocationError
from .located_revision import apply_located_claim_removals


def make_guarded_writer_node(writer):
    """Use normal Writer initially; structured removal on revision."""

    async def guarded_writer(state):
        notes = state.get("fact_check_notes")
        verdict = state.get("evidence_verdict")

        if verdict != "needs_revision":
            if notes is not None and str(notes).strip():
                raise ClaimLocationError(
                    "存在未解决的事实审核意见，"
                    "但缺少对应的失败证据记录；拒绝修订"
                )

            return await writer.run(state)

        if not isinstance(notes, str) or not notes.strip():
            raise ClaimLocationError(
                "证据审核失败，但缺少修订意见"
            )

        findings = state.get("evidence_findings")
        checked = state.get("evidence_checked")

        if (
            not isinstance(findings, list)
            or not findings
            or not all(isinstance(x, dict) for x in findings)
            or type(checked) is not int
            or checked != len(findings)
        ):
            raise ClaimLocationError(
                "失败证据记录缺失或数量不一致"
            )

        failed_statuses = {
            "unsupported",
            "contradicted",
            "insufficient_evidence",
        }

        if not any(
            item.get("status") in failed_statuses
            for item in findings
        ):
            raise ClaimLocationError(
                "证据审核失败，但没有可定位的失败事实"
            )

        required = (
            "introduction",
            "research_data",
            "conclusion",
        )

        if not all(key in state for key in required):
            raise ClaimLocationError(
                "报告正文状态不完整，拒绝结构化修订"
            )

        result = apply_located_claim_removals(
            state, findings
        )
        revised = result["state"]

        if not any(
            revised[key] != state[key]
            for key in required
        ):
            raise ClaimLocationError(
                "结构化修订未实际修改正文"
            )

        print(
            "[STRUCTURED_REVISION] "
            f"安全处理 {len(result['locations'])} "
            "条失败事实；必须重新审核"
        )

        # Only return modified report components.
        # The graph then routes back to Fact Checker.
        # Clear stale evidence so it cannot authorize publishing.
        return {
            "introduction": revised["introduction"],
            "research_data": revised["research_data"],
            "conclusion": revised["conclusion"],
            "evidence_verdict": "pending",
            "evidence_findings": [],
            "evidence_checked": 0,
        }

    return guarded_writer
