from __future__ import annotations
import json, tempfile, unittest, uuid
from pathlib import Path
from unittest import mock
import sys
ROOT=Path(__file__).parents[3]; sys.path.insert(0,str(ROOT/'tools/article-package'))
import acquire

def identity():
 return {'correlation_id':str(uuid.uuid4()),'provider_repository':'ulfbou/content','provider_commit':'a'*40,'publication_id':'2026.11.30.1','stable_channel':'stable','release_tag':'articles-2026.11.30.1','release_id':10,'asset_id':20,'asset_name':'articles-2026.11.30.1.zip','archive_sha256':'b'*64,'attempt':1}
def promotion(v):
 return {'schemaVersion':1,'providerRepository':v['provider_repository'],'providerCommit':v['provider_commit'],'publicationId':v['publication_id'],'packageFile':v['asset_name'],'packageSha256':v['archive_sha256'],'contractVersion':'1.0','product':'articles','source':{'type':'github-release','releaseTag':v['release_tag']}}
class ProofTests(unittest.TestCase):
 def run_proof(self,v,promo=None):
  release={'id':v['release_id'],'tag_name':v['release_tag'],'target_commitish':v['provider_commit'],'assets':[{'id':v['asset_id'],'name':v['asset_name']},{'id':30,'name':acquire.promotion_asset_name(v['publication_id'])}]}
  d=tempfile.TemporaryDirectory(); root=Path(d.name); payload=root/'payload.json'; payload.write_text(json.dumps({'identity':v})); out=root/'out'
  def download(asset_id,token,target): target.write_text(json.dumps(promo or promotion(v))) if asset_id==30 else target.write_bytes(b'zip')
  patches=(mock.patch.object(acquire,'request_json',return_value=release),mock.patch.object(acquire,'download_asset',side_effect=download),mock.patch.object(acquire,'sha256',return_value=v['archive_sha256']),mock.patch.object(acquire,'extract_safely',side_effect=lambda a,t:t.mkdir()),mock.patch.object(acquire.consumer,'verify',return_value={'schemaVersion':'1.0','articles':3,'slugs':['bias'],'files':10}))
  return d,payload,out,patches
 def test_exact_proof_validates_promotion_and_never_stable(self):
  v=identity(); d,payload,out,patches=self.run_proof(v)
  with d, patches[0] as request, patches[1], patches[2], patches[3], patches[4]: evidence=acquire.acquire_exact_proof('token',payload,out)
  self.assertNotIn('articles-stable',request.call_args.args[0]); self.assertEqual(evidence['publicationId'],v['publication_id']); self.assertEqual(evidence['promotionAssetId'],30); self.assertFalse(evidence['pagesDeploymentPerformed'])
 def test_publication_substitution_fails(self):
  v=identity(); bad=promotion(v); bad['publicationId']='2026.11.30.2'; d,payload,out,patches=self.run_proof(v,bad)
  with d, patches[0], patches[1], patches[2], patches[3], patches[4], self.assertRaisesRegex(acquire.AcquisitionError,'publicationId mismatch'): acquire.acquire_exact_proof('token',payload,out)
 def test_provider_commit_substitution_fails(self):
  v=identity(); bad=promotion(v); bad['providerCommit']='c'*40; d,payload,out,patches=self.run_proof(v,bad)
  with d, patches[0], patches[1], patches[2], patches[3], patches[4], self.assertRaisesRegex(acquire.AcquisitionError,'providerCommit mismatch'): acquire.acquire_exact_proof('token',payload,out)
 def test_attempt_other_than_one_fails_before_network(self):
  v=identity();v['attempt']=2
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/'p';p.write_text(json.dumps({'identity':v}))
   with mock.patch.object(acquire,'request_json') as request,self.assertRaisesRegex(acquire.AcquisitionError,'attempt 1'):acquire.acquire_exact_proof('token',p,Path(d)/'out')
   request.assert_not_called()
 def test_workflow_is_non_deploying_and_failure_durable(self):
  w=(ROOT/'.github/workflows/deploy-pages.yml').read_text(); proof=w.split('  correlation-proof:',1)[1].split('  build:',1)[0]
  self.assertIn('if: always()',proof);self.assertIn('failure.json',proof);self.assertNotIn('upload-pages-artifact',proof);self.assertNotIn('deploy-pages',proof);self.assertNotIn('github-pages',proof)
if __name__=='__main__':unittest.main()
