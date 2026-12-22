"""Offline checks for geographical joins and evidence-gated AI processing."""
import unittest
from ai_triage import baseline, extract, evaluate, LABELS
from geospatial import gap_color, COLORS, MISSING, polygon_path
from llm_extract import parse_and_validate

class ExtensionTests(unittest.TestCase):
    def test_map_bins_and_missing(self):
        self.assertEqual(gap_color(0), COLORS[0])
        self.assertEqual(gap_color(100), COLORS[-1])
        self.assertEqual(gap_color(None), MISSING)
        with self.assertRaises(ValueError):
            gap_color(-1)
    def test_polygon_path(self):
        geom={"type":"Polygon","coordinates":[[[60,10],[61,10],[60,11],[60,10]]]}
        self.assertTrue(polygon_path(geom).startswith("M "))
        self.assertTrue(polygon_path(geom).endswith(" Z"))
    def test_ai_triage(self):
        r={"id":"test","country":"NPL","reference_sector":"transport",
           "source_url":"https://example.org","text_type":"synthetic fixture",
           "text":"Improve roads and bridges."}
        def classifier(text, **kwargs):
            labels=[LABELS["transport"]]+[x for x in LABELS.values() if x!=LABELS["transport"]]
            return {"labels":labels,"scores":[.9,.025,.025,.025,.025]}
        row=extract(r,classifier)
        self.assertEqual(row["decision"],"transport")
        self.assertEqual(baseline(r["text"]),"transport")
        self.assertIn(row["review_evidence"],r["text"])
        self.assertEqual(evaluate([row])["top1_accuracy"],1)
    def test_abstain(self):
        r={"id":"test","country":"NPL","reference_sector":"transport",
           "source_url":"https://example.org","text_type":"synthetic fixture","text":"Improve access."}
        def classifier(text, **kwargs):
            return {"labels":list(LABELS.values()),"scores":[.22,.21,.2,.19,.18]}
        self.assertEqual(extract(r,classifier)["decision"],"review")
    def test_generative_evidence_gate(self):
        text="Improve roads in Nepal for rural households. Financing: USD 25 million."
        raw='{"intervention":"Improve roads","target_population":"rural households","location":"India","financing_amount":"USD 25 million"}'
        fields,status,rejected=parse_and_validate(raw,text)
        self.assertIsNone(fields["location"])
        self.assertEqual(fields["financing_amount"],"USD 25 million")
        self.assertEqual(status,"review")
        self.assertEqual(rejected,["location"])
    def test_invalid_json(self):
        fields,status,rejected=parse_and_validate("not JSON","text")
        self.assertEqual(status,"invalid_json")
        self.assertTrue(all(v is None for v in fields.values()))

if __name__=="__main__":
    unittest.main()
