# SPDX-License-Identifier: Apache-2.0
"""A saved analysis as a W3C PROV-JSON document (provenance.py, GET /api/analyses/<id>/prov)."""
from http.client import HTTPConnection
import json
import re
from tempfile import TemporaryDirectory
from threading import Thread
import unittest

import provenance
from workbench import Workbench, make_server

SHA = lambda c: c * 64
QNAME = re.compile(r"^([a-z]+):")
RELATION_ENDS = {"used": ("prov:activity", "prov:entity"), "wasGeneratedBy": ("prov:entity", "prov:activity"),
                 "wasAssociatedWith": ("prov:activity", "prov:agent"), "wasAttributedTo": ("prov:entity", "prov:agent"),
                 "wasDerivedFrom": ("prov:generatedEntity", "prov:usedEntity")}
KIND = {"prov:activity": "activity", "prov:entity": "entity", "prov:agent": "agent", "prov:generatedEntity": "entity",
        "prov:usedEntity": "entity"}


def analysis(**extra):
    view = {"comparison": {"engine": "deterministic-baseline-v1", "baseline_digest": SHA("b"), "source_sha256": SHA("a"),
                           "records": 400},
            "record": {"engine": "hypothesis-loop-v1", "trace_sha256": SHA("c")},
            "profile": {"engine": "deterministic-baseline-v1"}, "series": {"temp": {"curPts": [1, 2, 3]}}}
    return {"id": "an-0123456789abcdef", "saved_at": "2026-12-13T20:00:00Z", "file": "new.csv",
            "references": ["ref1.csv", "ref2.csv"], "as_of": "2026-01-02T02:40:00",
            "summary": {"state": "inconsistent", "findings": 2, "problems": 1, "records": 400, "columns": []},
            "run_id": None, "view": view, "ai": None, "review": None, **extra}


class ProvenanceTests(unittest.TestCase):
    def check_shape(self, doc):
        """PROV-JSON sections only; every relation joins declared nodes; every prefix is declared; times are typed."""
        self.assertLessEqual(set(doc), {"prefix", *provenance.SECTIONS})
        for section, ends in RELATION_ENDS.items():
            for body in doc.get(section, {}).values():
                for end in ends:
                    self.assertIn(body[end], doc[KIND[end]], (section, end))
        text = json.dumps(doc)
        for node in [n for s in ("entity", "activity", "agent") for n in doc.get(s, {})]:
            self.assertIn(QNAME.match(node).group(1), doc["prefix"])
        for value in re.findall(r'"(?:prov|aegis|xsd):[A-Za-z_]+"', text):
            self.assertIn(value.strip('"').split(":")[0], doc["prefix"])
        for body in [b for s in ("activity",) for b in doc.get(s, {}).values()]:
            self.assertEqual(body["prov:endTime"]["type"], "xsd:dateTime")

    def test_minimal_analysis(self):
        doc = provenance.document(analysis())
        self.check_shape(doc)
        self.assertEqual(sorted(doc["entity"]), ["aegis:file/" + SHA("a"), "aegis:reference/" + SHA("b"),
                                                 "aegis:result/an-0123456789abcdef"])
        result = doc["entity"]["aegis:result/an-0123456789abcdef"]
        self.assertEqual((result["aegis:state"], result["aegis:findings"], result["aegis:problems"]), ("inconsistent", 2, 1))
        self.assertEqual(result["aegis:investigation_trace_sha256"], SHA("c"))
        self.assertEqual(doc["entity"]["aegis:file/" + SHA("a")]["aegis:sha256"], SHA("a"))
        self.assertEqual(doc["activity"]["aegis:analysis/an-0123456789abcdef"]["aegis:as_of"], "2026-01-02T02:40:00")
        self.assertEqual(doc["agent"]["aegis:software/aegisflow"]["aegis:engines"],
                         "deterministic-baseline-v1, hypothesis-loop-v1")
        self.assertNotIn("wasAttributedTo", doc)  # no comment, no verdict
        self.assertNotIn("curPts", json.dumps(doc))  # the saved charts are not part of it

    def test_reference_files_comment_and_verdict(self):
        item = analysis(ai={"state": "answered", "text": "x"},
                        review={"verdict": "false_alarm", "note": "sensor serviced", "at": "2026-12-13T21:00:00Z"})
        item["view"]["refDigests"] = [{"name": "ref1.csv", "sha256": SHA("d")}, {"name": "ref2.csv", "sha256": SHA("e")},
                                      {"name": 5}, "junk"]
        doc = provenance.document(item)
        self.check_shape(doc)
        derived = [(r["prov:generatedEntity"], r["prov:usedEntity"]) for r in doc["wasDerivedFrom"].values()]
        self.assertIn(("aegis:reference/" + SHA("b"), "aegis:file/" + SHA("d")), derived)
        self.assertIn(("aegis:reference/" + SHA("b"), "aegis:file/" + SHA("e")), derived)
        self.assertEqual(doc["entity"]["aegis:comment/an-0123456789abcdef"], {"prov:type": "aegis:AdvisoryComment",
                                                                              "aegis:state": "answered"})
        self.assertNotIn('"x"', json.dumps(doc))  # the model's words are not copied
        verdict = doc["entity"]["aegis:review/an-0123456789abcdef"]
        self.assertEqual((verdict["aegis:verdict"], verdict["aegis:note"]), ("false alarm", "sensor serviced"))
        attributed = {(r["prov:entity"], r["prov:agent"]) for r in doc["wasAttributedTo"].values()}
        self.assertEqual(attributed, {("aegis:comment/an-0123456789abcdef", "aegis:model/local"),
                                      ("aegis:review/an-0123456789abcdef", "aegis:person/user")})

    def test_the_kept_evidence_is_named(self):
        full = analysis()
        full["view"]["evidence"] = {"twin": {"sensors": []}, "relations": {"findings": []}, "net": {}, "variation": None}
        result = "aegis:result/an-0123456789abcdef"
        self.assertEqual(provenance.document(full)["entity"][result]["aegis:evidence"], "relations, twin")
        self.assertNotIn("aegis:evidence", provenance.document(analysis())["entity"][result])
        full["view"]["evidence"] = ["twin"]  # not a record
        self.assertNotIn("aegis:evidence", provenance.document(full)["entity"][result])

    def test_a_view_without_hashes_still_gives_a_document(self):
        item = analysis(view={})
        doc = provenance.document(item)
        self.check_shape(doc)
        self.assertIn("aegis:file/an-0123456789abcdef-new", doc["entity"])
        self.assertEqual(doc["agent"]["aegis:software/aegisflow"]["aegis:engines"], "unknown")


class ProvenanceHttpTests(unittest.TestCase):
    def test_prov_over_http(self):
        with TemporaryDirectory() as directory:
            server = make_server(Workbench(directory, "/missing"), "prov-token")
            thread = Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                def call(path, body=None, token="prov-token"):
                    connection = HTTPConnection("127.0.0.1", server.server_port, timeout=5)
                    headers = {"Authorization": "Bearer " + token}
                    if body is not None:
                        headers["Content-Type"] = "application/json"
                    connection.request("POST" if body is not None else "GET", path,
                                       body=None if body is None else json.dumps(body).encode(), headers=headers)
                    response = connection.getresponse()
                    status, payload = response.status, response.read()
                    connection.close()
                    return status, payload
                item = analysis()
                request = {key: item[key] for key in ("file", "references", "as_of", "summary", "run_id", "view")}
                status, payload = call("/api/analyses/save", request)
                self.assertEqual(status, 200)
                ident = json.loads(payload)["id"]
                status, payload = call("/api/analyses/%s/prov" % ident)
                self.assertEqual(status, 200)
                doc = json.loads(payload)
                self.assertIn("aegis:result/" + ident, doc["entity"])
                self.assertEqual(call("/api/analyses/an-ffffffffffffffff/prov")[0], 404)
                self.assertEqual(call("/api/analyses/%s/prov" % ident, token="wrong")[0], 403)
            finally:
                server.shutdown()
                server.server_close()
                thread.join()


if __name__ == "__main__":
    unittest.main()
