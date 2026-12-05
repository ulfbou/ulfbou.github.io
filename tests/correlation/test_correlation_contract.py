import importlib.util, json, tempfile, unittest, uuid
from pathlib import Path
MODULE=Path(__file__).parents[2]/"tools/article-package/correlation_contract.py"
spec=importlib.util.spec_from_file_location("correlation_contract", MODULE); mod=importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
def valid():
 return {"correlation_id":str(uuid.uuid4()),"provider_repository":"ulfbou/content","provider_commit":"a"*40,"publication_id":"2026.12.05.1","stable_channel":"stable","release_tag":"article-publication-2026.12.05.1","release_id":12,"asset_id":34,"asset_name":"article-publication-2026.12.05.1.tar.gz","archive_sha256":"b"*64,"attempt":1}
class ContractTests(unittest.TestCase):
 def test_valid_identity_is_preserved(self):
  p=valid(); self.assertEqual(p, mod.validate(dict(p)))
 def test_stale_schema_unknown_field_is_rejected(self):
  p=valid();p["legacy"]=True
  with self.assertRaisesRegex(ValueError,"unknown fields"):mod.validate(p)
 def test_mismatched_provider_is_rejected(self):
  p=valid();p["provider_repository"]="someone/else"
  with self.assertRaisesRegex(ValueError,"provider_repository mismatch"):mod.validate(p)
 def test_replayed_attempt_zero_is_rejected(self):
  p=valid();p["attempt"]=0
  with self.assertRaisesRegex(ValueError,"positive integer"):mod.validate(p)
 def test_noncanonical_uuid_is_rejected(self):
  p=valid();p["correlation_id"]=p["correlation_id"].upper()
  with self.assertRaisesRegex(ValueError,"canonical lowercase UUIDv4"):mod.validate(p)
 def test_multiple_attempts_preserve_same_correlation(self):
  p=valid(); first=mod.validate(p); p["attempt"]=2; second=mod.validate(p)
  self.assertEqual(first["correlation_id"],second["correlation_id"]);self.assertEqual(2,second["attempt"])
if __name__=="__main__":unittest.main()
