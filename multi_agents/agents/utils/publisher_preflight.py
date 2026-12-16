"""Validate citation trace before publishing a report."""

import json
import os
import tempfile
from pathlib import Path

from .citation_trace import build_citation_trace
from .evidence_gate import require_approved_evidence
from .structured_fact_audit import require_approved_audit


def make_publisher_guard(publisher):
    """Wrap the existing PublisherAgent without changing its code."""

    async def guarded_publisher(state):
        # All checks happen BEFORE writing the report.
        require_approved_audit(state)
        require_approved_evidence(state)
        trace = build_citation_trace(state)

        output_dir = Path(publisher.output_dir)

        if not output_dir.is_dir():
            output_dir.mkdir(parents=True, exist_ok=True)

        trace_path = output_dir / "citation_trace.json"

        if trace_path.exists():
            raise FileExistsError(
                f"引用记录已经存在，拒绝覆盖: {trace_path}"
            )

        # Prepare JSON first, but do not publish it yet.
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            prefix=".citation_trace_",
            suffix=".tmp",
            dir=output_dir,
            delete=False,
        ) as handle:
            temp_path = Path(handle.name)
            json.dump(
                trace,
                handle,
                ensure_ascii=False,
                indent=2,
            )
            handle.write("\n")

        # Remember existing reports so old files cannot count as
        # successful output from this publication attempt.
        before = {
            p.name: (p.stat().st_mtime_ns, p.stat().st_size)
            for p in output_dir.glob("*.md")
            if p.is_file()
        }

        try:
            result = await publisher.run(state)

            written = []
            for p in output_dir.glob("*.md"):
                if not p.is_file():
                    continue
                stat = p.stat()
                signature = (stat.st_mtime_ns, stat.st_size)
                if stat.st_size > 0 and (
                    p.name not in before
                    or signature != before[p.name]
                ):
                    written.append(p.name)

            if not written:
                raise RuntimeError(
                    "Publisher 未生成新的非空 Markdown；"
                    "禁止发布 Citation Trace"
                )

            trace["report_files"] = sorted(written)
            temp_path.write_text(
                json.dumps(trace, ensure_ascii=False, indent=2)
                + "\n",
                encoding="utf-8",
            )

            # Atomic no-overwrite creation on the same filesystem.
            os.link(temp_path, trace_path)

        finally:
            temp_path.unlink(missing_ok=True)

        print(
            "[CITATION_TRACE] 已保存:",
            trace_path,
        )

        return result

    return guarded_publisher
