"""Build claim-to-evidence traces with strict consistency checks."""

from .evidence_gate import (
    EvidenceGateError,
    require_approved_evidence,
)


class CitationTraceError(RuntimeError):
    """Citation trace is incomplete or inconsistent."""


def _normalize(value):
    return " ".join(value.split()) if isinstance(value, str) else ""


def build_citation_trace(state):
    """Connect every approved fact to its verified source record.

    No network calls or model calls are made here.
    The actual source-quote check belongs to Evidence Verifier.
    """
    audit = state.get("fact_check_audit")

    if not isinstance(audit, dict):
        raise CitationTraceError("缺少结构化事实审核")

    if (
        audit.get("verdict") != "pass"
        or "fact_check_notes" not in state
        or state["fact_check_notes"] is not None
    ):
        raise CitationTraceError("事实审核未通过")

    try:
        require_approved_evidence(state)
    except EvidenceGateError as exc:
        raise CitationTraceError("证据审核未通过") from exc

    facts = audit.get("findings")
    evidence = state.get("evidence_findings")
    count = audit.get("claims_checked")

    if (
        not isinstance(facts, list)
        or not isinstance(evidence, list)
        or not facts
        or len(facts) > 5
        or type(count) is not int
        or count != len(facts)
        or len(facts) != len(evidence)
    ):
        raise CitationTraceError(
            "事实审核与证据审核的数量不一致"
        )

    traces = []

    for index, (fact, proof) in enumerate(
        zip(facts, evidence), 1
    ):
        if not isinstance(fact, dict) or not isinstance(proof, dict):
            raise CitationTraceError("事实或证据记录格式错误")

        claim = _normalize(fact.get("claim"))
        verified_claim = _normalize(proof.get("claim"))

        fact_url = fact.get("evidence_url")
        verified_url = proof.get("evidence_url")

        if not claim or claim != verified_claim:
            raise CitationTraceError(
                f"第 {index} 条事实与证据不匹配"
            )

        if (
            not isinstance(fact_url, str)
            or not fact_url.startswith("https://")
            or fact_url != verified_url
        ):
            raise CitationTraceError(
                f"第 {index} 条来源 URL 不匹配"
            )

        if (
            fact.get("status") != "supported"
            or proof.get("status") != "supported"
        ):
            raise CitationTraceError(
                f"第 {index} 条事实未获得支持"
            )

        quote = proof.get("evidence_quote")
        reason = proof.get("reason")

        if (
            not isinstance(quote, str)
            or len(_normalize(quote)) < 12
            or not _normalize(reason)
        ):
            raise CitationTraceError(
                f"第 {index} 条证据摘录或理由不完整"
            )

        traces.append({
            "claim_id": f"C{index:03d}",
            "claim": claim,
            "status": "supported",
            "source_url": verified_url,
            "evidence_quote": quote,
            "verification_reason": reason,
        })

    return {
        "schema_version": "0.7.1",
        "verdict": "pass",
        "claim_count": len(traces),
        "source_count": len({
            item["source_url"] for item in traces
        }),
        "citations": traces,
    }
