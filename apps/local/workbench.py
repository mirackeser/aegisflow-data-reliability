# SPDX-License-Identifier: Apache-2.0
"""Authenticated loopback workbench for retained local data investigations."""
import argparse
import base64
import hashlib
import hmac
import json
import os
from pathlib import Path
import re
import secrets
import sys
from datetime import datetime, timezone
from uuid import uuid4
from threading import Lock, Thread
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit
from agent_runs import Busy, RunManager, RunStore, knowledge_retriever, roles as agent_roles
from agent_summary import model_status, summarize as summarize_agent_runs
from plant import PlantController
from decision_store import DecisionStore
from schema_store import SchemaStore
from baseline_store import BaselineStore, from_base64
from analysis_store import AnalysisStore
from ledger_store import LedgerStore
from reference_store import ReferenceStore
from watch_store import FolderWatch
from label_store import LabelStore
import provenance
from knowledge_base import MAX_TEXT_BYTES, MAX_USER_DOCUMENTS, KnowledgeBase
from reference_documents import REFERENCE_DOCUMENTS
from passage_eval import evaluate as evaluate_passages
from retrieval_eval import evaluate as evaluate_retrieval

CHECKOUT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(CHECKOUT / 'tools'))
from check_postgres_local import qualify
from dataclasses import asdict
from aegisflow_dr.analysis import analyze_csv, apply_mapping, discover_schema
from aegisflow_dr.profiling import MAX_BYTES as PROFILE_MAX_BYTES, SENSITIVITY, profile_csv
from aegisflow_dr.tabular import MAX_INPUT_BYTES as TABLE_INPUT_BYTES, normalize as normalize_table
from aegisflow_dr.simulation import EvidenceNotReady
from functools import lru_cache

from aegisflow_dr.capability_map import capability_map
from aegisflow_dr.platform_map import platform_map
from aegisflow_dr.check_evaluation import evaluate as evaluate_checks
from aegisflow_dr.quality import summary as quality_summary
from aegisflow_dr.connectors import SourceCatalog
from aegisflow_dr.forecast import DEFAULT_LIMIT, project_all
from aegisflow_dr.cardinality import join_cardinality
from aegisflow_dr.consistency import compare as compare_sources
from aegisflow_dr.adaptive import propose as propose_reference
from aegisflow_dr.cases import recall as recall_cases
from aegisflow_dr.similar import similar_index
from aegisflow_dr.execution_view import build_plan
from aegisflow_dr.monitoring import monitor
from aegisflow_dr.pipeline import FAULTS, InputRejected, diagnose_csv, generate_orders
from aegisflow_dr.investigation import default_policy
from aegisflow_dr.storage import IncidentStore, initialize
from aegisflow_dr.storage.runs import InvestigationRuns
from aegisflow_dr.coordination.judge import review

# JSON bodies carry base64 file bytes (4/3 of the 5 MB CSV limit each, plus the JSON around them).
BASELINE_BODY_LIMITS = {'save': 36000000, 'compare': 7000000, 'investigate': 7000000, 'segments': 43000000, 'propose': 43000000,
                        'remove': 2048}
# An agent run carries at most seven 5 MB files as base64 (the file, a second file and five reference files:
# 7 x 6,666,668 bytes), plus names and the as-of time.
AGENT_RUN_BODY_LIMIT = 47_500_000
# A sensor profile request is one CSV at the engine's limit; the order tool's inspect and discover keep 1 MB.
PROFILE_BODY_LIMIT = PROFILE_MAX_BYTES
# A table file to convert (up to 5 MB as base64, plus its key); saved analyses carry the page's view of the result.
CONVERT_BODY_LIMIT = TABLE_INPUT_BYTES * 4 // 3 + 1024
ANALYSIS_BODY_LIMITS = {'save': 760000, 'annotate': 24000, 'review': 4096, 'remove': 256}
# At most 40 sensors with 100 distances each.
FORECAST_BODY_LIMIT = 120_000
REFERENCE_BODY_LIMITS = {'save': 34000000, 'get': 512, 'remove': 512}
# Folder watching: a folder path and a set name to start, one file name to take.
WATCH_BODY_LIMITS = {'start': 2048, 'stop': 64, 'take': 1024}
# The sensor dictionary: at most 500 entries of a column name, a label and a unit.
LABEL_BODY_LIMIT = 160000
# Simulated plant controls are small JSON objects.
PLANT_BODY_LIMIT = 256
# Committed synthetic files for the analysis page (tools/build_sensor_examples.py); served by exact name only.
SENSOR_EXAMPLES = ('reference.csv', 'unit_error.csv', 'calibration_offset.csv', 'missing_values.csv', 'missing_rows.csv', 'healthy.csv')
PLANT_INVESTIGATE = re.compile(r'/api/plant/incidents/(INC-[0-9]{4})/investigate')
PLANT_DECIDE = re.compile(r'/api/plant/incidents/(INC-[0-9]{4})/decision')
PLANT_INCIDENT = re.compile(r'/api/plant/incidents/(INC-[0-9]{4})(/evidence\.csv|/case)?')


def write_private(path, text):
    """Write ``text`` to ``path`` readable by the owner only, even when the file already existed with wider rights."""
    descriptor = os.open(path, os.O_CREAT | os.O_TRUNC | os.O_WRONLY, 0o600)
    with os.fdopen(descriptor, 'w') as stream:
        os.fchmod(stream.fileno(), 0o600)  # O_CREAT's mode applies only to a new file
        stream.write(text)


def secure_state_directory(root):
    """Owner-only rights on the state directory and every regular file directly in it, on every start."""
    os.chmod(root, 0o700)
    for path in Path(root).iterdir():
        if path.is_file() and not path.is_symlink():
            os.chmod(path, 0o600)


class Workbench:
    def __init__(self, directory, bindir):
        self.root = Path(directory)
        self.root.mkdir(mode=0o700, parents=True, exist_ok=True)
        secure_state_directory(self.root)
        self.bindir = bindir
        self.lock = Lock()
        self.kb = KnowledgeBase(self.root, REFERENCE_DOCUMENTS)
        self.knowledge = self.kb.knowledge
        self.schemas = SchemaStore(self.root)
        self.baselines = BaselineStore(self.root)
        self.analyses = AnalysisStore(self.root)
        self.ledger = LedgerStore(self.root)
        self.ledger.seal_existing(self.analyses.stored())
        self.record_lock = Lock()  # a change to a saved analysis and its ledger entry happen together
        self.references = ReferenceStore(self.root)
        self.watch = FolderWatch(self.root, self.references)
        self.labels = LabelStore(self.root)
        self.agents = RunManager(baselines=self.baselines, retriever=knowledge_retriever(self.kb), store=RunStore(self.root))
        self.model_status = model_status
        self.decisions = DecisionStore(self.root)
        self.plant = PlantController(lambda: self.agents, model_status=lambda: self.model_status(),
                                     decisions=self.decisions)
        self.state = {'status': 'IDLE', 'events': [], 'result': None, 'error': None,
                      'model': 'NOT_CONFIGURED', 'external_spend_usd': 0, 'history': [], 'scenario': 'suite',
                      'run_id': None, 'started_at': None, 'finished_at': None, 'meta': None, 'reviews': {}}
        path = self.root / 'state.json'
        if path.exists():
            self.state.update(json.loads(path.read_text()))
            self.state.setdefault('reviews', {}); self.state.setdefault('meta', None)
            if self.state['status'] == 'RUNNING':
                self.state.update(status='INTERRUPTED', error='Previous process stopped; no automatic resume.')
                self.save()

    def save(self):
        temporary = self.root / 'state.next'
        descriptor = os.open(temporary, os.O_CREAT | os.O_TRUNC | os.O_WRONLY, 0o600)
        with os.fdopen(descriptor, 'w') as stream:
            os.fchmod(stream.fileno(), 0o600)
            json.dump(self.state, stream)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, self.root / 'state.json')

    def change_analysis(self, action, request):
        """Save, annotate, review or remove a saved analysis and append the matching entry to the sealed record book."""
        if action == 'save':
            before = {item['id'] for item in self.analyses.stored()}
            result = self.analyses.save(request)
            after = {item['id']: item for item in self.analyses.stored()}
            for gone in sorted(before - set(after)):
                self.ledger.append('dropped', gone, None)
            self.ledger.append('saved', result['id'], after[result['id']])
            return result
        if action == 'remove':
            self.analyses.remove(request.get('id'))
            self.ledger.append('removed', request.get('id'), None)
            return {'removed': request.get('id')}
        result = self.analyses.annotate(request) if action == 'annotate' else self.analyses.review(request)
        item = next(i for i in self.analyses.stored() if i['id'] == result['id'])
        self.ledger.append('annotated' if action == 'annotate' else 'reviewed', result['id'], item)
        return result

    def snapshot(self):
        with self.lock:
            data = json.loads(json.dumps(self.state))
        current = [data] if data.get('run_id') and data.get('result') else []
        data['monitoring'] = monitor([*reversed(data['history']), *current])
        data['similar'] = similar_index([*current, *data['history']])
        return data

    def event(self, agent, state, description):
        with self.lock:
            self.state['events'].append({'agent': agent, 'state': state, 'description': description,
                                         'at': datetime.now(timezone.utc).isoformat()})
            self.save()

    def start(self, scenario='suite', payload=None, meta=None):
        if scenario == 'upload' and (type(payload) is not bytes or not 1 <= len(payload) <= 1000000):
            raise ValueError('Invalid CSV payload')
        if scenario not in ('suite', 'clean', 'null_total', 'duplicate_order', 'transformation', 'upload'):
            raise ValueError('Unsupported scenario')
        with self.lock:
            if self.state['status'] == 'RUNNING':
                return False
            if self.state['run_id'] is not None and self.state['status'] != 'IDLE':
                archive = {key: self.state[key] for key in ('run_id', 'scenario', 'status', 'started_at', 'finished_at', 'events', 'result', 'error', 'meta')}
                self.state['history'] = [archive, *self.state['history']][:20]
                kept = {self.state['run_id'], *(r['run_id'] for r in self.state['history'])}
                self.state['reviews'] = {k: v for k, v in self.state['reviews'].items() if k in kept}
            self.state.update(status='RUNNING', events=[], result=None, error=None, scenario=scenario,
                run_id=str(uuid4()), started_at=datetime.now(timezone.utc).isoformat(), finished_at=None,
                meta=meta if scenario == 'upload' else None)
            self.save()
        Thread(target=self.run, args=(payload, meta), daemon=True).start()
        return True

    def inspect_csv(self, payload):
        path = self.root / 'evidence.db'
        if not path.exists():
            initialize(path)
        store = IncidentStore(path)
        source = store.record(payload, request_key=self.state['run_id'])
        report = asdict(diagnose_csv(payload))
        record = InvestigationRuns(store).execute(source['incident_id'], default_policy(), request_key=self.state['run_id'])
        if record['trace']['status'] != 'COMPLETED':
            raise ValueError('Incomplete investigation')
        verified = InvestigationRuns(store).read(record['run_id'])
        proposal = {'version':'1', 'run_id':record['run_id'], 'incident_id':source['incident_id'],
            'assessment':record['trace']['assessment'],
            'evidence_sha256':sorted({record['trace']['source_sha256'],
                *(step['report_sha256'] for step in record['trace']['steps'])})}
        verdict = review(verified, proposal)
        if verdict['decision'] != 'ACCEPT':
            raise ValueError('Independent evidence verification rejected')
        analysis = analyze_csv(payload)
        kind = (self.state.get('meta') or {}).get('kind')
        origin = {'synthetic_sample': 'synthetic-sample', 'connected': 'connected-source'}.get(kind, 'local-upload')
        return {'status':'PASS', 'judge':verdict, 'source':origin,
            'write_denials':None,
            'existing_servers_accessed':False, 'live_model_calls':0,
            'cases':[{'case':'upload','assessment':record['trace']['assessment'],'rows':report['row_count'],
                'source_report':report, 'retained_run_id':record['run_id'], 'analysis':analysis,
                'steps':[{'tool':step['tool'],'report_sha256':step['report_sha256'],'report':step['report']}
                         for step in record['trace']['steps']]}]}

    REFERENCE_FOR_CHECK = {
        'missing_column': ('schema-contract', 'schema contract column renamed missing unexpected'),
        'unexpected_column': ('schema-contract', 'schema contract column renamed missing unexpected'),
        'not_null': ('missing-value-guidance', 'empty required value blank order_total identifier'),
        'unique': ('duplicate-guidance', 'duplicate order_id repeated records conflicting'),
        'amount_format': ('amount-format-guidance', 'invalid amount format decimal order_total'),
    }

    def finding_references(self, result):
        """Retrieve one verified, revision-bound reference per finding class that was observed."""
        found = {}
        for case in result.get('cases', []):
            for finding in (case.get('source_report') or {}).get('findings', []):
                source = self.REFERENCE_FOR_CHECK.get(finding['check'])
                if source is None or finding['check'] in found:
                    continue
                allowed = frozenset({source[0]})
                references = self.knowledge.retrieve('local', source[1], allowed_sources=allowed, limit=1)
                if not references or not all(self.knowledge.verify('local', r['citation_sha256'],
                        allowed_sources=allowed) for r in references):
                    raise ValueError('Reference validation failed')
                found[finding['check']] = references
        return found

    def run(self, payload=None, meta=None):
        try:
            csv_mode = payload is not None
            self.event('A09 / Contract check', 'RUNNING', 'Reading local CSV evidence' if csv_mode else 'Opening isolated PostgreSQL source')
            if not csv_mode and not self.bindir:
                raise ValueError('PostgreSQL scenario needs --postgres-bindir')
            result = self.inspect_csv(payload) if csv_mode else qualify(self.bindir, self.state['scenario'])
            self.event('A09 / Contract check', 'COMPLETED', 'Source checks completed; findings are recorded per scenario')
            if csv_mode:
                self.event('A10 / Data profiling', 'COMPLETED', 'Quality dimensions and record impact computed from exact counts')
                self.event('A26 / Evidence retention', 'COMPLETED', 'Exact input and checks retained with content hashes')
            self.event('A22 / Knowledge retrieval', 'RUNNING', 'Retrieving authorized, revision-bound reference')
            allowed = frozenset({'reconciliation-contract'} if self.state['scenario'] == 'transformation' else {'quality-contract'})
            query = 'transformation reconciliation expected observed' if self.state['scenario'] == 'transformation' else 'source quality missing duplicate'
            references = self.knowledge.retrieve('local', query, allowed_sources=allowed)
            if not references or not all(self.knowledge.verify('local', r['citation_sha256'],
                    allowed_sources=allowed) for r in references):
                raise ValueError('Reference validation failed')
            by_finding = self.finding_references(result) if csv_mode else {}
            self.event('A22 / Knowledge retrieval', 'COMPLETED', 'Reference provenance verified')
            self.event('A27 / Verification', 'COMPLETED', 'Retained CSV evidence and completed checks verified' if csv_mode else 'Expected assessments and three write denials verified')
            cases = result.get('cases', [])
            decision = (result.get('judge') or {}).get('decision', 'ACCEPT' if result.get('status') == 'PASS' else None)
            plan = build_plan(
                tools_run=frozenset(step['tool'] for case in cases for step in case.get('steps', [])),
                source_failed=any(case.get('assessment') == 'SOURCE_QUALITY_FAILURE' for case in cases),
                profiled=any('analysis' in case for case in cases),
                has_actions=any((case.get('analysis') or {}).get('actions') for case in cases),
                judge_decision=decision, retained=any(case.get('retained_run_id') for case in cases))
            with self.lock:
                result = {**result, 'references': references, 'finding_references': by_finding, 'plan': plan,
                          'scope': 'local deterministic inspection; no LLM inference'}
                if csv_mode and meta:
                    result['input'] = meta
                self.state.update(status='COMPLETED', finished_at=datetime.now(timezone.utc).isoformat(), result=result)
                self.save()
        except Exception:
            with self.lock:
                self.state.update(status='FAILED', finished_at=datetime.now(timezone.utc).isoformat(), error='Investigation failed; no source repair or model retry performed.')
                self.save()

    DECISIONS = ('accepted', 'dismissed', 'deferred')

    def review(self, run_id, action_id, decision):
        """Record a human triage decision. It never changes data; it only documents intent."""
        if decision not in self.DECISIONS:
            raise ValueError('Unsupported decision')
        with self.lock:
            run = next((r for r in (self.state, *self.state['history'])
                        if r.get('run_id') == run_id and r.get('result')), None)
            actions = {a['id'] for case in (run or {}).get('result', {}).get('cases', [])
                       for a in (case.get('analysis') or {}).get('actions', [])}
            if run is None or action_id not in actions:
                raise KeyError('Unknown action')
            self.state['reviews'].setdefault(run_id, {})[action_id] = {
                'decision': decision, 'decided_at': datetime.now(timezone.utc).isoformat(), 'reviewer': 'local-user'}
            self.save()


@lru_cache(maxsize=1)
def evaluation_report():
    # Deterministic and independent of any run; computed once per process.
    return json.dumps(evaluate_checks(include_heldout=True)).encode()


@lru_cache(maxsize=1)
def quality_report():
    # Every committed evaluation's headline numbers; deterministic, about ten seconds, so computed once per process. The
    # reports are read from this checkout: an installed package (the README's setup) has no docs/ or fixtures/ beside it.
    return json.dumps(quality_summary(CHECKOUT)).encode()


@lru_cache(maxsize=1)
def passage_report():
    return json.dumps(evaluate_passages()).encode()


@lru_cache(maxsize=1)
def retrieval_report():
    return json.dumps(evaluate_retrieval()).encode()


def start_link(port, token, page='/analyze'):
    """The one-click start address: the token rides in the URL fragment, which browsers never send to a server or in a
    Referer; the page reads it once, keeps it in memory and removes it from the address bar and history entry."""
    return f'http://127.0.0.1:{port}{page}#access={token}'


def _encoded_list(value):
    """A JSON list of base64 strings as bytes (at most five); anything else is rejected."""
    if type(value) is not list or len(value) > 5:
        raise InputRejected('Reference files must be a list of at most 5 base64 strings')
    return [from_base64(item) for item in value]


def make_server(workbench, token, port=0, catalog=None):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def respond(self, code, body, mime='application/json'):
            self.send_response(code)
            self.send_header('Content-Type', mime)
            self.send_header('Content-Length', str(len(body)))
            self.send_header('Cache-Control', 'no-store')
            self.send_header('X-Content-Type-Options', 'nosniff')
            self.send_header('Referrer-Policy', 'no-referrer')
            self.send_header('Content-Security-Policy', "default-src 'self'; script-src 'self'; style-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
            self.end_headers()
            self.wfile.write(body)

        def local_host(self):
            """Only this computer's own address (127.0.0.1 or localhost on this port): blocks DNS rebinding."""
            return self.headers.get('Host') in (f'127.0.0.1:{self.server.server_port}',
                                                f'localhost:{self.server.server_port}')

        def authorized(self):
            own = 'http://' + str(self.headers.get('Host'))
            return (self.local_host()
                and hmac.compare_digest(self.headers.get('Authorization', '').encode(), ('Bearer ' + token).encode())
                and self.headers.get('Origin', own) == own)

        def do_GET(self):
            if not self.local_host():
                self.respond(403, b'{}'); return
            if self.path == '/api/session':
                # The page on this computer takes its session by itself: there is no key to paste. Another site cannot
                # read this answer (no CORS header; the Host check blocks DNS rebinding) and a cross-site request is
                # refused. Changing requests still carry the session in a header, which a form on another site cannot.
                if self.headers.get('Sec-Fetch-Site', 'same-origin') not in ('same-origin', 'none'):
                    self.respond(403, b'{}'); return
                self.respond(200, json.dumps({'token': token}).encode()); return
            pages = ('/', '/analyze', '/office', '/saved', '/overview', '/sources', '/investigations', '/activity', '/knowledge', '/history', '/evidence', '/quality', '/agents', '/flow', '/incident', '/report')
            assets = {**{page: ('index.html', 'text/html; charset=utf-8') for page in pages},
                      '/app.js': ('app.js', 'text/javascript'), '/i18n.js': ('i18n.js', 'text/javascript'),
                      '/presentation.js': ('presentation.js', 'text/javascript'), '/charts.js': ('charts.js', 'text/javascript'), '/strings.js': ('strings.js', 'text/javascript'), '/workspace.js': ('workspace.js', 'text/javascript'), '/knowledgebase.js': ('knowledgebase.js', 'text/javascript'), '/schemaregistry.js': ('schemaregistry.js', 'text/javascript'), '/profile.js': ('profile.js', 'text/javascript'), '/baseline.js': ('baseline.js', 'text/javascript'), '/flow.js': ('flow.js', 'text/javascript'), '/command.js': ('command.js', 'text/javascript'), '/incident.js': ('incident.js', 'text/javascript'), '/report.js': ('report.js', 'text/javascript'), '/quality.js': ('quality.js', 'text/javascript'), '/sensor.js': ('sensor.js', 'text/javascript'), '/agentflow.js': ('agentflow.js', 'text/javascript'), '/saved.js': ('saved.js', 'text/javascript'), '/office.js': ('office.js', 'text/javascript'), '/challenge.js': ('challenge.js', 'text/javascript'), '/network.js': ('network.js', 'text/javascript'), '/twin.js': ('twin.js', 'text/javascript'), '/context.js': ('context.js', 'text/javascript'), '/ledger.js': ('ledger.js', 'text/javascript'), '/preflight.js': ('preflight.js', 'text/javascript'), '/palette.js': ('palette.js', 'text/javascript'), '/tour.js': ('tour.js', 'text/javascript'),
                      **{'/examples/' + name: ('examples/' + name, 'text/csv; charset=utf-8') for name in SENSOR_EXAMPLES},
                      '/style.css': ('style.css', 'text/css'), '/favicon.svg': ('favicon.svg', 'image/svg+xml')}
            page = self.path.split('?', 1)[0]
            if page != self.path and page in pages:  # a page link with a query, e.g. /flow?run=<id>
                self.respond(200, Path(__file__).with_name('index.html').read_bytes(), 'text/html; charset=utf-8')
            elif self.path in assets:
                name, mime = assets[self.path]
                self.respond(200, Path(__file__).parent.joinpath(name).read_bytes(), mime)
            elif self.path == '/api/capabilities' and self.authorized():
                self.respond(200, json.dumps(capability_map()).encode())
            elif self.path == '/api/platform' and self.authorized():
                self.respond(200, json.dumps(platform_map()).encode())
            elif self.path == '/api/knowledge' and self.authorized():
                self.respond(200, json.dumps({'documents': workbench.kb.documents(), 'rejected_on_load': workbench.kb.rejected_on_load,
                                              'limits': {'documents': MAX_USER_DOCUMENTS, 'bytes': MAX_TEXT_BYTES}}).encode())
            elif self.path == '/api/schemas' and self.authorized():
                self.respond(200, json.dumps(workbench.schemas.overview()).encode())
            elif self.path == '/api/references' and self.authorized():
                self.respond(200, json.dumps(workbench.references.overview()).encode())
            elif self.path == '/api/labels' and self.authorized():
                self.respond(200, json.dumps(workbench.labels.overview()).encode())
            elif self.path == '/api/watch' and self.authorized():
                self.respond(200, json.dumps(workbench.watch.status()).encode())
            elif self.path == '/api/ledger' and self.authorized():
                # The sealed record book: is the hash chain whole, and does every saved analysis match its last seal?
                self.respond(200, json.dumps(workbench.ledger.verify(workbench.analyses.stored())).encode())
            elif self.path == '/api/analyses' and self.authorized():
                self.respond(200, json.dumps(workbench.analyses.overview()).encode())
            elif self.path.startswith('/api/analyses/') and self.path.endswith('/prov') and self.authorized():
                # The saved analysis as a W3C PROV-JSON document, for an audit outside the tool.
                try:
                    self.respond(200, provenance.dumps(workbench.analyses.get(self.path[len('/api/analyses/'):-len('/prov')])))
                except KeyError:
                    self.respond(404, b'{"error": "NOT_FOUND"}')
            elif self.path.startswith('/api/analyses/') and self.authorized():
                try:
                    self.respond(200, json.dumps(workbench.analyses.get(self.path.removeprefix('/api/analyses/'))).encode())
                except KeyError:
                    self.respond(404, b'{"error": "NOT_FOUND"}')
            elif self.path == '/api/baselines' and self.authorized():
                self.respond(200, json.dumps(workbench.baselines.overview()).encode())
            elif self.path == '/api/passages' and self.authorized():
                self.respond(200, passage_report())
            elif self.path == '/api/retrieval' and self.authorized():
                self.respond(200, retrieval_report())
            elif self.path == '/api/evaluation' and self.authorized():
                self.respond(200, evaluation_report())
            elif self.path == '/api/quality' and self.authorized():
                self.respond(200, quality_report())
            elif self.path == '/api/sources' and self.authorized():
                listing = {'configured': catalog is not None, 'sources': catalog.sources() if catalog else []}
                self.respond(200, json.dumps(listing).encode())
            elif self.path == '/api/state' and self.authorized():
                self.respond(200, json.dumps(workbench.snapshot()).encode())
            elif self.path == '/api/plant/state' and self.authorized():
                self.respond(200, json.dumps(workbench.plant.state()).encode())
            elif PLANT_INCIDENT.fullmatch(self.path) and self.authorized():
                self.plant_incident(*PLANT_INCIDENT.fullmatch(self.path).groups())
            elif self.path == '/api/agents/roles' and self.authorized():
                self.respond(200, json.dumps(agent_roles()).encode())
            elif self.path == '/api/agents/summary' and self.authorized():
                self.respond(200, json.dumps(summarize_agent_runs(workbench.agents.records())).encode())
            elif self.path == '/api/agents/model' and self.authorized():
                self.respond(200, json.dumps(workbench.model_status()).encode())
            elif self.path == '/api/agents/runs' and self.authorized():
                self.respond(200, json.dumps(workbench.agents.summaries()).encode())
            elif self.path.startswith('/api/agents/runs/') and self.authorized():
                try:
                    detail = workbench.agents.detail(self.path.removeprefix('/api/agents/runs/'))
                except KeyError:
                    self.respond(404, b'{"error": "NOT_FOUND"}'); return
                self.respond(200, json.dumps(detail).encode())
            elif self.path.startswith('/api/agents/stream?') and self.authorized():
                self.agent_stream()
            else:
                self.respond(403, b'{}')

        def plant_incident(self, incident_id, part):
            """One plant incident as JSON, its case file (``/case``), or its frozen evidence window as a CSV download."""
            csv = part == '/evidence.csv'
            try:
                if csv:
                    body = workbench.plant.evidence_csv(incident_id)
                elif part == '/case':
                    body = json.dumps(workbench.plant.case_file(incident_id)).encode()
                else:
                    body = json.dumps(workbench.plant.incident(incident_id)).encode()
            except KeyError:
                self.respond(404, b'{"error": "NOT_FOUND"}'); return
            except EvidenceNotReady as error:
                self.respond(409, json.dumps({'error': 'EVIDENCE_NOT_READY', 'evidence': error.evidence}).encode()); return
            if not csv:
                self.respond(200, body); return
            self.send_response(200)
            for name, value in (('Content-Type', 'text/csv; charset=utf-8'), ('Content-Length', str(len(body))),
                                ('Content-Disposition', f'attachment; filename="{incident_id}-evidence.csv"'),
                                ('Cache-Control', 'no-store'), ('X-Content-Type-Options', 'nosniff'),
                                ('Referrer-Policy', 'no-referrer'),
                                ('Content-Security-Policy', "default-src 'none'; frame-ancestors 'none'")):
                self.send_header(name, value)
            self.end_headers()
            self.wfile.write(body)

        def agent_stream(self):
            """Server-Sent Events of one run: ``id:`` is the live seq; resumes after ``Last-Event-ID``; ends after the run."""
            try:
                query = parse_qs(urlsplit(self.path).query, keep_blank_values=True, max_num_fields=2)
            except ValueError:
                query = {}
            last = self.headers.get('Last-Event-ID', '0') or '0'
            if (set(query) != {'run'} or len(query['run']) != 1 or not last.isascii() or not last.isdecimal()
                    or len(last) > 6):
                self.respond(400, b'{}'); return
            run_id, after = query['run'][0], int(last)
            if not workbench.agents.exists(run_id):
                self.respond(404, b'{"error": "NOT_FOUND"}'); return
            self.send_response(200)
            for name, value in (('Content-Type', 'text/event-stream; charset=utf-8'), ('Cache-Control', 'no-store'),
                                ('X-Content-Type-Options', 'nosniff'), ('Referrer-Policy', 'no-referrer'),
                                ('Content-Security-Policy', "default-src 'none'; frame-ancestors 'none'")):
                self.send_header(name, value)
            self.end_headers()
            try:
                while True:
                    try:
                        events, done, error = workbench.agents.wait(run_id, after, workbench.agents.heartbeat_s)
                    except KeyError:  # dropped from the bounded history while this reader waited
                        events, done, error = [], True, 'RUN_UNAVAILABLE'
                    frames = []
                    for event in events:
                        frames.append('id: %d\nevent: agent\ndata: %s\n\n' % (event['seq'], json.dumps(event)))
                        after = event['seq']
                    if done and not events:
                        frames.append('event: end\ndata: %s\n\n' % json.dumps({'error': error}))
                    elif not frames:
                        frames.append(': heartbeat\n\n')
                    self.wfile.write(''.join(frames).encode())
                    self.wfile.flush()
                    if done and not events:
                        return
            except (BrokenPipeError, ConnectionResetError, TimeoutError, OSError):
                return  # the reader went away; the run itself continues

        def read_body(self, mime, limit):
            """Return the bounded request body, or None after sending the refusal."""
            if (not self.authorized() or self.headers.get('Transfer-Encoding') is not None
                    or len(self.headers.get_all('Content-Length', [])) != 1
                    or self.headers.get('Content-Type') != mime):
                self.respond(403, b'{}'); return None
            try:
                raw_length = self.headers['Content-Length']
                if not raw_length.isascii() or not raw_length.isdecimal():
                    raise ValueError('Invalid length')
                length = int(raw_length)
                if not 1 <= length <= limit:
                    self.respond(413, b'{}'); return None
                self.connection.settimeout(5)
                payload = self.rfile.read(length)
                if len(payload) != length:
                    raise ValueError('Incomplete body')
                return payload
            except (ValueError, TimeoutError, OSError):
                self.respond(400, b'{}'); return None

        def source_name(self):
            raw = self.headers.get('X-Source-Name', '')
            cleaned = ''.join(c for c in raw[:80] if c.isprintable() and c not in '<>"\'\\/')
            return cleaned.strip() or None

        def do_POST(self):
            if self.path in ('/api/inspect', '/api/discover', '/api/profile'):
                payload = self.read_body('text/csv', PROFILE_BODY_LIMIT if self.path == '/api/profile' else 1000000)
                if payload is None:
                    return
                try:
                    if self.path == '/api/discover':
                        self.respond(200, json.dumps(discover_schema(payload)).encode()); return
                    if self.path == '/api/profile':
                        k = SENSITIVITY[self.headers.get('X-Sensitivity') or 'normal']  # unknown -> KeyError -> 400
                        self.respond(200, json.dumps(profile_csv(payload, k)).encode()); return
                    meta = {'kind': 'file', 'name': self.source_name(), 'source_sha256': hashlib.sha256(payload).hexdigest(),
                            'mapping': None}
                    raw_mapping = self.headers.get('X-Column-Mapping')
                    if raw_mapping:
                        if len(raw_mapping) > 512:
                            raise ValueError('Mapping too large')
                        meta['mapping'] = json.loads(raw_mapping)
                        payload = apply_mapping(payload, meta['mapping'])
                    else:
                        diagnose_csv(payload)
                    self.respond(202 if workbench.start('upload', payload, meta) else 409, b'{}')
                except InputRejected as error:
                    self.respond(422, json.dumps({'error': 'INPUT_REJECTED', 'message': str(error)}).encode())
                except (ValueError, TypeError, KeyError):
                    self.respond(400, b'{}')
                return
            if self.path in ('/api/knowledge/add', '/api/knowledge/remove', '/api/knowledge/search'):
                body = self.read_body('application/json', 60000)
                if body is None:
                    return
                try:
                    request = json.loads(body)
                    if type(request) is not dict:
                        raise ValueError('Object required')
                    if self.path.endswith('/add'):
                        result = workbench.kb.add(request.get('name'), request.get('text'))
                    elif self.path.endswith('/remove'):
                        workbench.kb.remove(request.get('source'))
                        result = {'removed': request['source']}
                    else:
                        result = {'results': workbench.kb.search(request.get('query'), request.get('limit', 5))}
                    self.respond(200, json.dumps(result).encode())
                except InputRejected as error:
                    self.respond(422, json.dumps({'error': 'INPUT_REJECTED', 'message': str(error)}).encode())
                except (ValueError, TypeError):
                    self.respond(400, b'{}')
                return
            if self.path in ('/api/baselines/save', '/api/baselines/compare', '/api/baselines/investigate',
                             '/api/baselines/segments', '/api/baselines/propose', '/api/baselines/remove'):
                body = self.read_body('application/json', BASELINE_BODY_LIMITS[self.path.rsplit('/', 1)[1]])
                if body is None:
                    return
                try:
                    request = json.loads(body)
                    if type(request) is not dict:
                        raise ValueError('Object required')
                    if self.path.endswith('/save'):
                        encoded = request.get('references_b64')
                        if type(encoded) is not list:
                            raise InputRejected('references_b64 must be a list of base64 strings')
                        result = workbench.baselines.save(request.get('name'), [from_base64(item) for item in encoded],
                            request.get('freshness_sla_seconds'), request.get('replace', False), request.get('analysis', False))
                    elif self.path.endswith('/compare'):
                        result = workbench.baselines.compare(request.get('name'), from_base64(request.get('csv_b64')),
                                                             request.get('as_of'))
                    elif self.path.endswith('/investigate'):
                        result = workbench.baselines.investigate(request.get('name'), from_base64(request.get('csv_b64')),
                                                                 request.get('as_of'))
                    elif self.path.endswith('/segments'):
                        encoded = request.get('references_b64')
                        if type(encoded) is not list:
                            raise InputRejected('references_b64 must be a list of base64 strings')
                        result = workbench.baselines.segments(request.get('name'), from_base64(request.get('csv_b64')),
                                                              [from_base64(item) for item in encoded],
                                                              workbench.labels.overview()['labels'], request.get('as_of'))
                        # Earlier analyses a person judged, with findings like these: shown, never applied.
                        result['cases'] = recall_cases(result['signature'], workbench.analyses.library())
                    elif self.path.endswith('/propose'):
                        # A proposal for a new reference set; it is saved only by the person, as a new set.
                        encoded = request.get('references_b64')
                        if type(encoded) is not list:
                            raise InputRejected('references_b64 must be a list of base64 strings')
                        result = propose_reference([from_base64(item) for item in encoded],
                                                   from_base64(request.get('csv_b64')),
                                                   mode=request.get('mode', 'add'), as_of=request.get('as_of'))
                    else:
                        result = workbench.baselines.remove(request.get('name'))
                    self.respond(200, json.dumps(result).encode())
                except KeyError:
                    self.respond(404, b'{"error": "NOT_FOUND"}')
                except InputRejected as error:
                    self.respond(422, json.dumps({'error': 'INPUT_REJECTED', 'message': str(error)}).encode())
                except (ValueError, TypeError):
                    self.respond(400, b'{}')
                return
            if self.path == '/api/convert':
                body = self.read_body('application/json', CONVERT_BODY_LIMIT)
                if body is None:
                    return
                try:
                    request = json.loads(body)
                    if type(request) is not dict or set(request) != {'data_b64'}:
                        raise ValueError('Object with data_b64 required')
                    table = normalize_table(from_base64(request['data_b64']))
                    table['csv_b64'] = base64.b64encode(table.pop('csv')).decode()
                    self.respond(200, json.dumps(table).encode())
                except InputRejected as error:
                    self.respond(422, json.dumps({'error': 'INPUT_REJECTED', 'message': str(error)}).encode())
                except (ValueError, TypeError):
                    self.respond(400, b'{}')
                return
            if self.path == '/api/labels/save':
                body = self.read_body('application/json', LABEL_BODY_LIMIT)
                if body is None:
                    return
                try:
                    self.respond(200, json.dumps(workbench.labels.save(json.loads(body))).encode())
                except InputRejected as error:
                    self.respond(422, json.dumps({'error': 'INPUT_REJECTED', 'message': str(error)}).encode())
                except (ValueError, TypeError):
                    self.respond(400, b'{}')
                return
            if self.path in ('/api/watch/start', '/api/watch/stop', '/api/watch/take'):
                body = self.read_body('application/json', WATCH_BODY_LIMITS[self.path.rsplit('/', 1)[1]])
                if body is None:
                    return
                try:
                    request = json.loads(body)
                    if type(request) is not dict:
                        raise ValueError('Object required')
                    if self.path.endswith('/start'):
                        result = workbench.watch.start(request)
                    elif self.path.endswith('/stop'):
                        result = workbench.watch.stop()
                    else:
                        result = workbench.watch.take(request.get('name'))
                    self.respond(200, json.dumps(result).encode())
                except KeyError:
                    self.respond(404, b'{"error": "NOT_FOUND"}')
                except InputRejected as error:
                    self.respond(422, json.dumps({'error': 'INPUT_REJECTED', 'message': str(error)}).encode())
                except (ValueError, TypeError):
                    self.respond(400, b'{}')
                return
            if self.path in ('/api/references/save', '/api/references/get', '/api/references/remove'):
                body = self.read_body('application/json', REFERENCE_BODY_LIMITS[self.path.rsplit('/', 1)[1]])
                if body is None:
                    return
                try:
                    request = json.loads(body)
                    if type(request) is not dict:
                        raise ValueError('Object required')
                    if self.path.endswith('/save'):
                        result = workbench.references.save(request)
                    elif self.path.endswith('/get'):
                        result = workbench.references.get(request.get('name'))
                    else:
                        workbench.references.remove(request.get('name'))
                        result = {'removed': request.get('name')}
                    self.respond(200, json.dumps(result).encode())
                except KeyError:
                    self.respond(404, b'{"error": "NOT_FOUND"}')
                except InputRejected as error:
                    self.respond(422, json.dumps({'error': 'INPUT_REJECTED', 'message': str(error)}).encode())
                except (ValueError, TypeError):
                    self.respond(400, b'{}')
                return
            if self.path == '/api/analyses/forecast':
                # The distances come from the page's own list of saved analyses; nothing is stored.
                body = self.read_body('application/json', FORECAST_BODY_LIMIT)
                if body is None:
                    return
                try:
                    request = json.loads(body)
                    if type(request) is not dict:
                        raise ValueError('Object required')
                    self.respond(200, json.dumps(project_all(request.get('series'), request.get('limit', DEFAULT_LIMIT))).encode())
                except InputRejected as error:
                    self.respond(422, json.dumps({'error': 'INPUT_REJECTED', 'message': str(error)}).encode())
                except (ValueError, TypeError, RecursionError):
                    self.respond(400, b'{}')
                return
            if self.path in ('/api/analyses/save', '/api/analyses/annotate', '/api/analyses/review', '/api/analyses/remove'):
                body = self.read_body('application/json', ANALYSIS_BODY_LIMITS[self.path.rsplit('/', 1)[1]])
                if body is None:
                    return
                try:
                    request = json.loads(body)
                    if type(request) is not dict:
                        raise ValueError('Object required')
                    with workbench.record_lock:
                        result = workbench.change_analysis(self.path.rsplit('/', 1)[1], request)
                    self.respond(200, json.dumps(result).encode())
                except KeyError:
                    self.respond(404, b'{"error": "NOT_FOUND"}')
                except InputRejected as error:
                    self.respond(422, json.dumps({'error': 'INPUT_REJECTED', 'message': str(error)}).encode())
                except (ValueError, TypeError, RecursionError):
                    self.respond(400, b'{}')
                return
            if self.path in ('/api/schemas/register', '/api/schemas/contract'):
                body = self.read_body('application/json', 120000)
                if body is None:
                    return
                try:
                    request = json.loads(body)
                    if type(request) is not dict:
                        raise ValueError('Object required')
                    if self.path.endswith('/register'):
                        result = workbench.schemas.register(request.get('subject'), request.get('columns'))
                    else:
                        result = workbench.schemas.set_contract(request.get('subject'), request.get('version'))
                    self.respond(200, json.dumps(result).encode())
                except InputRejected as error:
                    self.respond(422, json.dumps({'error': 'INPUT_REJECTED', 'message': str(error)}).encode())
                except (ValueError, TypeError):
                    self.respond(400, b'{}')
                return
            if self.path == '/api/source/compare':
                body = self.read_body('application/json', 2048)
                if body is None:
                    return
                try:
                    if catalog is None:
                        raise InputRejected('No source directory is configured')
                    request = json.loads(body)
                    exports = [catalog.export(request[side]['source'], request[side].get('table')) for side in ('first', 'second')]
                    result = compare_sources(exports[0][0], exports[1][0])
                    result['cardinality'] = join_cardinality(exports[0][0], exports[1][0])
                    result['provenance'] = {'first': exports[0][1], 'second': exports[1][1]}
                    result['complete'] = not any(meta['sampled'] for _, meta in exports)
                    self.respond(200, json.dumps(result).encode())
                except InputRejected as error:
                    self.respond(422, json.dumps({'error': 'INPUT_REJECTED', 'message': str(error)}).encode())
                except (KeyError, ValueError, TypeError, AttributeError):
                    self.respond(400, b'{}')
                return
            if self.path in ('/api/source/tables', '/api/source/discover', '/api/source/inspect'):
                body = self.read_body('application/json', 2048)
                if body is None:
                    return
                try:
                    if catalog is None:
                        raise InputRejected('No source directory is configured')
                    request = json.loads(body)
                    name, table = request['source'], request.get('table')
                    if self.path == '/api/source/tables':
                        self.respond(200, json.dumps(catalog.tables(name)).encode()); return
                    payload, provenance = catalog.export(name, table)
                    if self.path == '/api/source/discover':
                        self.respond(200, json.dumps({**discover_schema(payload), 'provenance': provenance}).encode()); return
                    mapping = request.get('mapping')
                    meta = {'kind': 'connected', 'name': name if table is None else f'{name}:{table}',
                            'source_sha256': hashlib.sha256(payload).hexdigest(), 'mapping': mapping,
                            'provenance': provenance}
                    if mapping:
                        payload = apply_mapping(payload, mapping)
                    else:
                        diagnose_csv(payload)
                    self.respond(202 if workbench.start('upload', payload, meta) else 409, b'{}')
                except InputRejected as error:
                    self.respond(422, json.dumps({'error': 'INPUT_REJECTED', 'message': str(error)}).encode())
                except (KeyError, ValueError, TypeError):
                    self.respond(400, b'{}')
                return
            if self.path == '/api/corrections/copy':
                body = self.read_body('application/json', AGENT_RUN_BODY_LIMIT)
                if body is None:
                    return
                try:
                    request = json.loads(body)
                    if type(request) is not dict:
                        raise ValueError('Object required')
                    copy, report = workbench.agents.corrected_copy(request.get('run_id'), from_base64(request.get('csv_b64')))
                    self.respond(200, json.dumps({'csv_b64': base64.b64encode(copy).decode('ascii'), 'report': report}).encode())
                except KeyError:
                    self.respond(404, b'{"error": "UNKNOWN_RUN"}')
                except InputRejected as error:
                    self.respond(422, json.dumps({'error': 'INPUT_REJECTED', 'message': str(error)}).encode())
                except (ValueError, TypeError):
                    self.respond(400, b'{}')
                return
            if self.path in ('/api/agents/run', '/api/agents/approval'):
                body = self.read_body('application/json', AGENT_RUN_BODY_LIMIT if self.path.endswith('/run') else 1024)
                if body is None:
                    return
                try:
                    request = json.loads(body)
                    if type(request) is not dict:
                        raise ValueError('Object required')
                    if self.path.endswith('/approval'):
                        result = {'decisions': workbench.agents.decide(request.get('run_id'), request.get('item'),
                                                                       request.get('decision'))}
                        self.respond(200, json.dumps(result).encode()); return
                    second, payload = request.get('second_csv_b64'), from_base64(request.get('csv_b64'))
                    if request.get('mapping') is not None:  # the same explicit column mapping as the inspection
                        payload = apply_mapping(payload, request['mapping'])
                    run_id = workbench.agents.start(
                        payload, baseline=request.get('baseline'),
                        as_of=request.get('as_of'), second=None if second is None else from_base64(second),
                        name=request.get('name'), team=request.get('team', 'catalog'),
                        references=_encoded_list(request.get('references_b64', [])))
                    self.respond(202, json.dumps({'run_id': run_id}).encode())
                except Busy:
                    self.respond(409, b'{"error": "BUSY"}')
                except KeyError:
                    self.respond(404, b'{"error": "NOT_FOUND"}')
                except InputRejected as error:
                    self.respond(422, json.dumps({'error': 'INPUT_REJECTED', 'message': str(error)}).encode())
                except (ValueError, TypeError):
                    self.respond(400, b'{}')
                return
            if self.path in ('/api/plant/control', '/api/plant/inject', '/api/plant/clear') or PLANT_INVESTIGATE.fullmatch(self.path) \
                    or PLANT_DECIDE.fullmatch(self.path):
                body = self.read_body('application/json', PLANT_BODY_LIMIT)
                if body is None:
                    return
                try:
                    request = json.loads(body)
                    if type(request) is not dict:
                        raise ValueError('Object required')
                    if self.path.endswith('/control'):
                        result = workbench.plant.control(request.get('action'), request.get('speed'))
                    elif self.path.endswith('/inject'):
                        result = workbench.plant.inject(request.get('fault'), request.get('sensor'))
                    elif self.path.endswith('/clear'):
                        result = workbench.plant.clear(request.get('fault_id'))
                    elif PLANT_DECIDE.fullmatch(self.path):
                        result = workbench.plant.decide(PLANT_DECIDE.fullmatch(self.path).group(1), request)
                    else:
                        run_id = workbench.plant.investigate(PLANT_INVESTIGATE.fullmatch(self.path).group(1))
                        self.respond(202, json.dumps({'run_id': run_id}).encode()); return
                    self.respond(200, json.dumps(result).encode())
                except Busy:
                    self.respond(409, b'{"error": "BUSY"}')
                except EvidenceNotReady as error:
                    self.respond(409, json.dumps({'error': 'EVIDENCE_NOT_READY', 'evidence': error.evidence}).encode())
                except KeyError:
                    self.respond(404, b'{"error": "NOT_FOUND"}')
                except InputRejected as error:
                    self.respond(422, json.dumps({'error': 'INPUT_REJECTED', 'message': str(error)}).encode())
                except (ValueError, TypeError):
                    self.respond(400, b'{}')
                return
            if self.path == '/api/review':
                body = self.read_body('application/json', 1024)
                if body is None:
                    return
                try:
                    request = json.loads(body)
                    workbench.review(request['run_id'], request['action_id'], request['decision'])
                    self.respond(200, b'{}')
                except KeyError:
                    self.respond(404, b'{}')
                except (ValueError, TypeError):
                    self.respond(400, b'{}')
                return
            if self.path.startswith('/api/sample/'):
                fault = self.path.removeprefix('/api/sample/')
                if (fault not in FAULTS or not self.authorized() or self.headers.get('Content-Length', '0') != '0'
                        or self.headers.get('Transfer-Encoding') is not None):
                    self.respond(403, b'{}'); return
                meta = {'kind': 'synthetic_sample', 'name': 'synthetic-' + fault, 'fault': fault, 'mapping': None}
                self.respond(202 if workbench.start('upload', generate_orders(fault=fault), meta) else 409, b'{}')
                return
            scenario = self.path.removeprefix('/api/run/') if self.path.startswith('/api/run/') else 'suite'
            if (self.path not in ('/api/run', '/api/run/clean', '/api/run/null_total', '/api/run/duplicate_order', '/api/run/transformation') or not self.authorized()
                    or self.headers.get('Content-Length', '0') != '0'
                    or self.headers.get('Transfer-Encoding') is not None):
                self.respond(403, b'{}'); return
            self.respond(202 if workbench.start(scenario) else 409, b'{}')

    return ThreadingHTTPServer(('127.0.0.1', port), Handler)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--state-dir', required=True)
    parser.add_argument('--postgres-bindir', help='PostgreSQL bin folder; only the legacy order-database scenario needs it')
    parser.add_argument('--port', type=int, default=8765)
    parser.add_argument('--source-dir', help='directory whose CSV and SQLite files are exposed read-only')
    parser.add_argument('--open', action='store_true', help='open the signed-in page in the default browser (no token to paste)')
    args = parser.parse_args()
    workbench = Workbench(args.state_dir, args.postgres_bindir)
    token = secrets.token_urlsafe(32)
    write_private(Path(args.state_dir) / 'access-token', token)
    server = make_server(workbench, token, args.port, SourceCatalog(args.source_dir) if args.source_dir else None)
    address = f'http://127.0.0.1:{server.server_port}/analyze'
    print(f'Local workbench: {address} (no key needed on this computer)', flush=True)
    if args.open:
        import webbrowser
        webbrowser.open(address)
        print('Opened the analysis page in your browser.', flush=True)
    Thread(target=quality_report, daemon=True).start()  # warm the quality summary before the page asks for it
    server.serve_forever()
