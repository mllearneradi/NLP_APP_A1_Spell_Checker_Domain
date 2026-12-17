import json
import unittest
from domain_spell.engine import osa
from domain_spell import DomainSpellChecker, correct_text

class DomainSpellTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.checker=DomainSpellChecker()
    def test_distance_transposition(self):
        self.assertEqual(osa("abdc","abcd"),1)
        self.assertEqual(osa("x","xy"),1)
        self.assertEqual(osa("cat","cut"),1)
        self.assertEqual(osa("bcat","cat"),1)
    def test_domain_protection(self):
        s="The ECG and HbA1c were recorded."
        r=self.checker.analyze(s,"healthcare")
        self.assertEqual(r["corrected"],s)
        self.assertTrue(any(d["action"]=="protected" and d["original"]=="ECG" for d in r["decisions"]))
    def test_candidate_and_original_offset(self):
        source="Review the leukoctye count.\nThe BP is normal."
        r=self.checker.analyze(source,"healthcare")
        self.assertEqual(r["corrected"],"Review the leukocyte count.\nThe BP is normal.")
        for c in r["changes"]:
            self.assertEqual(source[c["start"]:c["end"]],c["original"])
        self.assertEqual(r["changes"][0]["candidates"][0]["word"],"leukocyte")
    def test_unknown_token_and_identifiers(self):
        source="myVar P2024 qzzzzzzzz"
        r=self.checker.analyze(source,"software",threshold=.95)
        self.assertEqual(source,r["corrected"])
    def test_domain_detection(self):
        self.assertEqual(self.checker.identify_domain("ECG hypertension")[0],"healthcare")
        self.assertEqual(self.checker.identify_domain("Kubernetes webhook")[0],"software")
        self.assertEqual(self.checker.identify_domain("ECG Kubernetes")[0],"mixed")
        self.assertEqual(self.checker.identify_domain("A pleasant morning.")[0],"general")
    def test_threshold(self):
        lower=self.checker.analyze("The leukoctye count was checked.","healthcare",threshold=.55)
        higher=self.checker.analyze("The leukoctye count was checked.","healthcare",threshold=1.0)
        self.assertGreater(len(lower["changes"]),len(higher["changes"]))
    def test_adapter_serialization(self):
        self.assertEqual(json.loads(json.dumps(correct_text("The reposiory uses Python.","software")))["strategy"],"adaptive")
    def test_input_validation(self):
        with self.assertRaises(ValueError): self.checker.analyze("test",strategy="invalid")
        with self.assertRaises(ValueError): self.checker.analyze("test",threshold=1.1)
    def test_grammar_not_changed(self):
        self.assertEqual(self.checker.analyze("The API are open.","software")["corrected"],"The API are open.")

if __name__=="__main__": unittest.main()
