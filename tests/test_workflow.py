import asyncio
import json
import os
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

from multi_agents.main import open_task, EXAMPLE_TASK
from multi_agents.agents.fact_review import route_fact_check, MaxFactCheckRevisionsExceededError
from multi_agents.agents.utils.structured_fact_audit import validate_audit, FactAuditError
from multi_agents.agents.utils.evidence_gate import require_approved_evidence, make_evidence_update, EvidenceGateError
from multi_agents.agents.utils.citation_trace import build_citation_trace, CitationTraceError
from multi_agents.agents.utils.publisher_preflight import make_publisher_guard
from multi_agents.agents.utils.github_raw_source import github_raw_text_url
from multi_agents.agents.utils.plain_text_revision_router import make_guarded_writer_node, RevisionError

URL = "https://example.com/docs"
FACT = {"claim": "Routing supports a map.", "status": "supported", "reason": "Source supports claim.", "evidence_url": URL}
PROOF = {**FACT, "evidence_quote": "Routing supports a map of destinations."}
AUDIT = {"verdict": "pass", "claims_checked": 1, "findings": [FACT]}
STATE = {"fact_check_audit": AUDIT, "fact_check_notes": None, "evidence_verdict": "pass", "evidence_checked": 1, "evidence_findings": [PROOF]}

class WorkflowTests(unittest.TestCase):
    def test_example_task(self):
        with patch.dict(os.environ, {"STRATEGIC_LLM": "openai:glm-test"}):
            task = open_task(EXAMPLE_TASK, query="Research topic")
        self.assertEqual(task["query"], "Research topic")
        self.assertEqual(task["model"], "glm-test")
        self.assertTrue(task["publish_formats"]["markdown"])

    def test_task_requires_markdown(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "task.json"
            path.write_text(json.dumps({"query": "Test", "model": "model", "publish_formats": {"pdf": True}}))
            with self.assertRaises(ValueError):
                open_task(path)

    def test_task_rejects_invalid_limit(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "task.json"
            path.write_text(json.dumps({"query": "Test", "model": "model", "max_fact_check_revisions": True}))
            with self.assertRaises(ValueError):
                open_task(path)

    def test_audit_accepts_valid_input(self):
        self.assertEqual(validate_audit(AUDIT, URL)["verdict"], "pass")

    def test_audit_rejects_unknown_source(self):
        audit = validate_audit(AUDIT, "https://other.example/docs")
        self.assertEqual(audit["verdict"], "needs_revision")
        self.assertEqual(audit["findings"][0]["status"], "insufficient_evidence")

    def test_evidence_pass(self):
        self.assertTrue(require_approved_evidence(STATE))

    def test_evidence_rejects_missing_quote(self):
        state = deepcopy(STATE)
        state["evidence_findings"][0]["evidence_quote"] = ""
        with self.assertRaises(EvidenceGateError):
            require_approved_evidence(state)

    def test_evidence_rejects_wrong_count(self):
        with self.assertRaises(EvidenceGateError):
            require_approved_evidence({**STATE, "evidence_checked": 2})

    def test_revision_update_and_limit(self):
        proof = {**PROOF, "status": "insufficient_evidence"}
        result = {"evidence_verdict": "needs_revision", "evidence_checked": 1, "evidence_findings": [proof]}
        update = make_evidence_update({"fact_check_revision_count": 0}, result)
        self.assertEqual(update["fact_check_revision_count"], 1)
        self.assertEqual(route_fact_check(update, 1), "revise")
        with self.assertRaises(MaxFactCheckRevisionsExceededError):
            route_fact_check({**update, "fact_check_revision_count": 2}, 1)

    def test_trace_consistency(self):
        trace = build_citation_trace(STATE)
        self.assertEqual(trace["claim_count"], 1)
        self.assertEqual(trace["citations"][0]["source_url"], URL)

    def test_trace_rejects_claim_mismatch(self):
        state = deepcopy(STATE)
        state["evidence_findings"][0]["claim"] = "Different claim"
        with self.assertRaises(CitationTraceError):
            build_citation_trace(state)

    def test_github_document_mapping(self):
        self.assertEqual(github_raw_text_url("https://github.com/org/repo/blob/main/docs/readme.md"), "https://raw.githubusercontent.com/org/repo/main/docs/readme.md")
        tree = "https://github.com/org/repo/tree/main/docs"
        self.assertEqual(github_raw_text_url(tree), tree)

    def test_publisher_guard_blocks_before_write(self):
        class Publisher:
            async def run(self, state):
                raise AssertionError("Invalid state must not invoke publisher")
        with self.assertRaises(EvidenceGateError):
            asyncio.run(make_publisher_guard(Publisher())({**STATE, "evidence_verdict": "pending"}))

    def test_publisher_guard_writes_trace(self):
        with tempfile.TemporaryDirectory() as d:
            class Publisher:
                output_dir = d
                async def run(self, state):
                    (Path(d) / "report.md").write_text("# Report")
                    return {"report": "# Report"}
            asyncio.run(make_publisher_guard(Publisher())(STATE))
            trace = json.loads((Path(d) / "citation_trace.json").read_text())
            self.assertEqual(trace["report_files"], ["report.md"])

    def test_revision_invalidates_prior_approval(self):
        state = {**STATE, "fact_check_notes": "Revise claim", "evidence_verdict": "needs_revision", "evidence_findings": [{**PROOF, "status": "insufficient_evidence"}], "fact_check_revision_count": 1, "task": {"query": "Test", "model": "model", "max_fact_check_revisions": 1}, "introduction": "Old intro", "research_data": ["Old section"], "conclusion": "Old conclusion"}
        async def fake_model(prompt, model):
            return "Revised text."
        out = asyncio.run(make_guarded_writer_node(None, fake_model)(state))
        self.assertEqual(out["fact_check_audit"], {})
        self.assertEqual(out["evidence_verdict"], "pending")
        self.assertEqual(state["introduction"], "Old intro")

    def test_revision_rejects_new_url(self):
        state = {**STATE, "fact_check_notes": "Revise claim", "evidence_verdict": "needs_revision", "evidence_findings": [{**PROOF, "status": "insufficient_evidence"}], "fact_check_revision_count": 1, "task": {"query": "Test", "model": "model", "max_fact_check_revisions": 1}, "introduction": "Old intro", "research_data": ["Old section"], "conclusion": "Old conclusion"}
        async def fake_model(prompt, model):
            return "New text https://unknown.example/source"
        with self.assertRaises(RevisionError):
            asyncio.run(make_guarded_writer_node(None, fake_model)(state))
