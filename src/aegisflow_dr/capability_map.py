# SPDX-License-Identifier: Apache-2.0
"""Which of the 36 design-catalog roles correspond to code that really exists.

The catalog is a design catalog: every role there is ``planned``. This map states, per role, how much of
it code in this repository covers, and names that code so a test can confirm it is there: a deterministic
check, an agent-runtime executor (``aegisflow_dr.agents``) or a sensor-team duty (``aegisflow_dr.sensor_team``).
Nothing here is an autonomous agent. A02, A22, A23, A29 and A30 can ask the optional local model, and only for
advisory text the Judge checks. A23 is ``unavailable`` because the role is the model's suggestion itself: its executor
(``agents.executors.reasoning:hypothesis_generator``) runs only when the local model answers. A29 is ``disabled`` outside
the sensor team (read-only policy); in the sensor analysis it asks the model for remediation options.
"""
from __future__ import annotations

import importlib
import json
from importlib.resources import files

STATUSES = ("implemented", "partial", "unavailable", "disabled", "planned")

# role -> (status, "module:attribute" evidence anchors). Roles absent from this table are planned.
COVERAGE: dict[str, tuple[str, tuple[str, ...]]] = {
    "A01": ("implemented", ("aegisflow_dr.agents.executors.orchestration:global_supervisor",)),
    "A02": ("implemented", ("aegisflow_dr.agents.executors.orchestration:investigation_planner",)),
    "A03": ("implemented", ("aegisflow_dr.agents.executors.orchestration:dynamic_agent_router",)),
    "A04": ("implemented", ("aegisflow_dr.agents.executors.orchestration:dependency_planner",)),
    "A05": ("implemented", ("aegisflow_dr.agents.executors.orchestration:budget_controller", "aegisflow_dr.agents.runtime:Budget")),
    "A06": ("implemented", ("aegisflow_dr.agents.executors.orchestration:recovery_coordinator",)),
    "A07": ("partial", ("apps/local/workbench.py:Workbench.snapshot",)),
    "A08": ("partial", ("aegisflow_dr.monitoring:monitor",)),
    "A09": ("implemented", ("aegisflow_dr.pipeline:diagnose_csv",)),
    "A10": ("implemented", ("aegisflow_dr.analysis:discover_schema", "aegisflow_dr.analysis:analyze_csv")),
    "A11": ("partial", ("aegisflow_dr.monitoring:monitor", "aegisflow_dr.baseline:compare")),
    "A12": ("partial", ("aegisflow_dr.agents.executors.specialists:log_trace_analyst", "aegisflow_dr.sensor_team:error_markers")),
    "A13": ("implemented", ("aegisflow_dr.batch:downstream",)),
    "A14": ("partial", ("aegisflow_dr.sensor_team:sql_crosscheck",)),
    "A15": ("partial", ("aegisflow_dr.agents.executors.specialists:incremental_load_investigator",)),
    "A16": ("partial", ("aegisflow_dr.sensor_team:replay",)),
    "A17": ("partial", ("aegisflow_dr.analysis:record_issues",)),
    "A18": ("implemented", ("aegisflow_dr.cardinality:join_cardinality",)),
    "A19": ("implemented", ("aegisflow_dr.batch:run_batch",)),
    "A20": ("partial", ("aegisflow_dr.monitoring:monitor", "aegisflow_dr.baseline:compare")),
    "A21": ("implemented", ("aegisflow_dr.consistency:compare",)),
    "A22": ("partial", ("aegisflow_dr.similar:similar_runs",)),
    "A23": ("unavailable", ()),
    # A fixed catalog of simulated mechanisms with deterministic probes; no model, no root cause (F04).
    "A24": ("partial", ("aegisflow_dr.hypotheses:investigate",)),
    "A25": ("partial", ("aegisflow_dr.hypotheses:investigate",)),
    "A26": ("implemented", ("aegisflow_dr.storage.store:IncidentStore",)),
    "A27": ("implemented", ("aegisflow_dr.coordination.judge:review",)),
    "A28": ("partial", ("aegisflow_dr.hypotheses:investigate",)),
    "A29": ("disabled", ()),
    "A30": ("partial", ("aegisflow_dr.agents.executors.remediation:patch_proposal", "aegisflow_dr.sensor_team:corrections")),
    "A31": ("partial", ("aegisflow_dr.agents.executors.remediation:sandbox_validation", "aegisflow_dr.sensor_team:sandbox")),
    "A32": ("partial", ("aegisflow_dr.agents.executors.remediation:regression_backfill_validator", "aegisflow_dr.sensor_team:regression")),
    "A33": ("implemented", ("apps/local/workbench.py:Workbench.review",)),
    "A34": ("implemented", ("aegisflow_dr.agents.executors.governance:policy_access_reviewer",)),
    "A35": ("implemented", ("aegisflow_dr.agents.executors.governance:agentops_cost",)),
    "A36": ("partial", ("aegisflow_dr.check_evaluation:evaluate",)),
}


def _roles() -> list[dict]:
    return json.loads(files("aegisflow_dr").joinpath("data/agent-catalog.json").read_text("utf-8"))


def capability_map() -> dict:
    roles = []
    for role in _roles():
        status, anchors = COVERAGE.get(role["agent_id"], ("planned", ()))
        name, priority = role["name_priority"].split(" · ")
        roles.append({"agent_id": role["agent_id"], "name": name, "priority": priority, "status": status,
                      "implemented_by": list(anchors)})
    counts = {status: sum(1 for r in roles if r["status"] == status) for status in STATUSES}
    return {"total": len(roles), "counts": counts, "roles": roles}


def resolve(anchor: str):
    """Import ``module:attribute`` (dotted attributes allowed); raises if the named code is missing."""
    module, attribute = anchor.split(":")
    target = importlib.import_module(module)
    for part in attribute.split("."):
        target = getattr(target, part)
    return target
