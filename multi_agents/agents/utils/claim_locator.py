"""V1.1.7 deterministic claim locator.

Locates exact disputed claim text in report components.
No network, LLM, publishing, or text modification.
"""

import re


class ClaimLocationError(RuntimeError):
    pass


def _documents(state):
    if not isinstance(state, dict):
        raise ClaimLocationError("报告状态不是对象")

    for field in ("introduction", "conclusion"):
        value = state.get(field, "")
        if not isinstance(value, str):
            raise ClaimLocationError(
                f"{field} 必须是字符串"
            )
        if value.strip():
            yield field, None, None, value

    research_data = state.get("research_data", [])

    if not isinstance(research_data, list):
        raise ClaimLocationError(
            "research_data 必须是列表"
        )

    for index, entry in enumerate(research_data):
        if isinstance(entry, str):
            yield "research_data", index, None, entry

        elif isinstance(entry, dict) and entry:
            for section, body in entry.items():
                if (
                    not isinstance(section, str)
                    or not isinstance(body, str)
                ):
                    raise ClaimLocationError(
                        "研究章节键和值必须是字符串"
                    )

                yield "research_data", index, section, body

        else:
            raise ClaimLocationError(
                "存在无效研究章节"
            )


def locate_disputed_claims(state, findings):
    """Return unique exact-match locations for failed claims.

    Raises on absent or ambiguous claims.
    An exact match is only a location candidate,
    not proof of factual correctness.
    """

    if not isinstance(findings, list) or not findings:
        raise ClaimLocationError("缺少证据审核记录")

    locations = []
    documents = list(_documents(state))

    for finding in findings:
        if not isinstance(finding, dict):
            raise ClaimLocationError("事实记录不是对象")

        status = finding.get("status")

        if status == "supported":
            continue

        if status not in (
            "unsupported",
            "contradicted",
            "insufficient_evidence",
        ):
            raise ClaimLocationError("事实状态不合法")

        claim = finding.get("claim")

        if not isinstance(claim, str) or not claim.strip():
            raise ClaimLocationError("缺少失败事实内容")

        claim = claim.strip()
        matches = []

        for field, section_index, section, body in documents:
            paragraphs = re.split(r"\n[ \t]*\n", body)

            for paragraph_index, paragraph in enumerate(paragraphs):
                if claim in paragraph:
                    matches.append({
                        "field": field,
                        "section_index": section_index,
                        "section": section,
                        "paragraph_index": paragraph_index,
                    })

        if len(matches) == 0:
            raise ClaimLocationError(
                "无法定位失败事实：" + claim[:160]
            )

        if len(matches) > 1:
            raise ClaimLocationError(
                "失败事实存在多个候选位置：" + claim[:160]
            )

        locations.append({
            "claim": claim,
            "status": status,
            "evidence_url": finding.get("evidence_url"),
            **matches[0],
        })

    return locations
