"""V1.1.8: location-aware conservative redaction.

No LLM, network or publisher access.
This module does not modify its input state.
"""

from copy import deepcopy
import re

from .claim_locator import (
    ClaimLocationError,
    locate_disputed_claims,
)


# Only remove clearly labeled reference links.
# Other Markdown links may contain substantive content.
CITATION_LINK = re.compile(
    r"\[(?:source|citation|ref|来源|参考|证据|\d+)\]"
    r"\(https?://[^)\s]+\)",
    re.IGNORECASE,
)


def _paragraphs(text):
    return re.split(r"\n[ \t]*\n", text)


def _normalized(text):
    text = CITATION_LINK.sub("", text)
    text = re.sub(r"\(\s*\)", "", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip().strip(
        " \t\r\n.!?。！？;；"
    )


def _body(state, key):
    field, index, section = key

    if field in ("introduction", "conclusion"):
        return state[field]

    entry = state["research_data"][index]

    if section is None:
        return entry

    return entry[section]


def _set_body(state, key, value):
    field, index, section = key

    if field in ("introduction", "conclusion"):
        state[field] = value
    elif section is None:
        state["research_data"][index] = value
    else:
        state["research_data"][index][section] = value


def _has_substance(text):
    return any(
        line.strip()
        and not line.lstrip().startswith("#")
        and line.strip() not in ("---", "***", "___")
        for line in text.splitlines()
    )


def apply_located_claim_removals(state, findings):
    """Return {'state': revised_state, 'locations': locations}.

    Removes only uniquely located, standalone disputed
    paragraphs. Raises on ambiguous, mixed or empty results.
    """

    locations = locate_disputed_claims(state, findings)

    if not locations:
        raise ClaimLocationError(
            "没有需要修订的失败事实，禁止空修订"
        )

    removals = {}

    # Validate every removal before changing any content.
    for location in locations:
        key = (
            location["field"],
            location["section_index"],
            location["section"],
        )
        index = location["paragraph_index"]
        claim = location["claim"]

        original = _body(state, key)
        paragraphs = _paragraphs(original)
        paragraph = paragraphs[index]

        if paragraph.count(claim) != 1:
            raise ClaimLocationError(
                "失败事实在同一段落中重复，拒绝自动删除"
            )

        if _normalized(paragraph) != _normalized(claim):
            raise ClaimLocationError(
                "存在混合事实或附加内容，"
                "无法安全删除整个段落：" + claim[:120]
            )

        selected = removals.setdefault(key, set())

        if index in selected:
            raise ClaimLocationError(
                "多条失败事实指向同一段落，拒绝自动处理"
            )

        selected.add(index)

    revised = deepcopy(state)

    # Apply all validated removals to the copied state.
    for key, indices in removals.items():
        original = _body(revised, key)
        paragraphs = _paragraphs(original)

        remaining = [
            paragraph
            for i, paragraph in enumerate(paragraphs)
            if i not in indices
        ]

        new_body = "\n\n".join(remaining).strip()

        if not _has_substance(new_body):
            raise ClaimLocationError(
                "修订后章节缺少实质内容，拒绝提交"
            )

        _set_body(revised, key, new_body)

    # Postcondition: every disputed exact string is absent
    # from the complete revised report.
    for location in locations:
        claim = location["claim"]

        all_text = [
            revised.get("introduction", ""),
            revised.get("conclusion", ""),
        ]

        for entry in revised.get("research_data", []):
            if isinstance(entry, str):
                all_text.append(entry)
            elif isinstance(entry, dict):
                all_text.extend(entry.values())

        if claim in "\n\n".join(all_text):
            raise ClaimLocationError(
                "修订后仍包含失败事实，拒绝提交："
                + claim[:120]
            )

    return {
        "state": revised,
        "locations": locations,
    }
