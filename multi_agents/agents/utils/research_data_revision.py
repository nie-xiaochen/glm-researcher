
import re

_CLAIM_LINE = re.compile(
    r"(?m)^\s*(?:\d+[.)、]\s*)?事实[:：]\s*(.+?)\s*$"
)
_SOURCE_LINE = re.compile(
    r"(?m)^\s*来源[:：]\s*(https?://\S+)"
)


def redact_disputed_paragraphs(research_data, notes):
    # V1.1.2: deterministic, conservative body repair.
    # Never substitutes unsupported claims with invented facts.
    if not isinstance(research_data, list):
        raise RuntimeError(
            "research_data 结构无效，禁止静默修订"
        )
    if not isinstance(notes, str) or not notes.strip():
        raise RuntimeError("缺少有效修订意见")

    bad_urls = {
        url.rstrip(".,;:!?)")
        for url in _SOURCE_LINE.findall(notes)
    }
    bad_claims = {
        claim.strip()
        for claim in _CLAIM_LINE.findall(notes)
    }

    # V1.1.5 CLAIM-ONLY MATCH
    # Never remove a paragraph merely for citing a disputed URL.
    if not bad_claims:
        raise RuntimeError(
            "修订意见缺少可识别的事实条目，禁止自动放行"
        )

    def repair(text):
        if not isinstance(text, str) or not text.strip():
            raise RuntimeError(
                "研究章节正文无效，禁止静默修订"
            )

        blocks = re.split(r"\n[ \t]*\n", text)

        # V1.1.6 MIXED-PARAGRAPH GUARD
        # Avoid deleting several independent sentences together.
        for block in blocks:
            if not any(claim in block for claim in bad_claims):
                continue

            without_refs = re.sub(
                r"\[[^\]]+\]\([^)]+\)", "", block
            )
            without_refs = re.sub(
                r"https?://\S+", "", without_refs
            )

            sentences = re.split(
                r"(?<=[.!?])\s+(?=[A-Z])|(?<=[。！？])",
                without_refs,
            )

            meaningful = [
                sentence.strip()
                for sentence in sentences
                if sentence.strip()
            ]

            if len(meaningful) > 1:
                raise RuntimeError(
                    "存在混合事实段落：无法安全只删除错误断言，"
                    "拒绝自动修订"
                )

        retained = [
            block for block in blocks
            if not (
                any(claim in block for claim in bad_claims)
            )
        ]

        if len(retained) == len(blocks):
            return text

        updated = "\n\n".join(retained).strip()

        if not updated or not any(
            block.strip()
            and not block.lstrip().startswith("#")
            for block in retained
        ):
            raise RuntimeError(
                "修订会删除章节全部实质内容，拒绝继续发布"
            )

        return updated

    updated = []

    for entry in research_data:
        if isinstance(entry, str):
            updated.append(repair(entry))
        elif isinstance(entry, dict) and entry:
            if not all(isinstance(k, str) for k in entry):
                raise RuntimeError("章节键类型无效")
            updated.append({
                key: repair(value)
                for key, value in entry.items()
            })
        else:
            raise RuntimeError("研究章节结构无效")

    # V1.1.3 MATCH GUARD
    # No change means the disputed body content was not repaired.
    if updated == research_data:
        raise RuntimeError(
            "证据审核要求修订，但没有匹配到可删除的正文段落；"
            "禁止将未修改的 research_data 当作修订成功"
        )

    # V1.1.4 PER-CLAIM GUARD
    # Every disputed claim must be located and removed.
    if not bad_claims:
        raise RuntimeError(
            "修订意见缺少可识别的事实条目，禁止自动放行"
        )

    def flatten(data):
        values = []
        for entry in data:
            if isinstance(entry, str):
                values.append(entry)
            elif isinstance(entry, dict):
                values.extend(entry.values())
            else:
                raise RuntimeError("研究章节结构无效")
        if not all(isinstance(v, str) for v in values):
            raise RuntimeError("研究章节正文必须是字符串")
        return "\n\n".join(values)

    before = flatten(research_data)
    after = flatten(updated)

    for claim in sorted(bad_claims):
        if claim not in before:
            raise RuntimeError(
                "存在未覆盖的失败事实："
                "未在研究章节中找到原始断言："
                + claim[:180]
            )

        if claim in after:
            raise RuntimeError(
                "存在未处理的失败事实："
                "修订后仍保留原始断言："
                + claim[:180]
            )


    return updated
