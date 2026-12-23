import importlib.util,sys,hashlib,tempfile,unittest,copy,json,io
from contextlib import redirect_stdout
from pathlib import Path
p=Path(__file__).resolve().parents[1]/'tools/store-tested-draft.py'
spec=importlib.util.spec_from_file_location('deliver_draft',p);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
class Fake:
    def __init__(self):
        self.release=None;self.assets=[];self.ref=None;self.private=True;self.writes=[];self.bad_digest=False
    def request(self,method,path,**kw):
        if method!="GET":self.writes.append((method,path))
        if path=="":return {"private":self.private,"visibility":"private" if self.private else "public","full_name":m.REPO}
        if path.startswith('/git/ref'):return self.ref
        if path.startswith('/releases?'):return [copy.deepcopy(self.release)] if self.release else []
        if path=='/releases':
            self.release=dict(kw["data"],id=42,html_url=f"https://github.com/{m.REPO}/releases/tag/untagged-fixture",author={"login":"github-actions[bot]"});return self.release
        if path=='/releases/42':return copy.deepcopy(self.release)
        if path=="/releases/42/assets?per_page=100":return copy.deepcopy(self.assets)
        if method=="POST" and path.startswith("/releases/42/assets?name="):
            f=kw["asset"];self.assets.append({"name":f.name,"size":f.stat().st_size,"state":"uploaded","digest":"sha256:"+("0"*64 if self.bad_digest else hashlib.sha256(f.read_bytes()).hexdigest()),"id":5,"url":f"https://api.github.com/repos/{m.REPO}/releases/assets/5","uploader":{"login":"github-actions[bot]"}});return self.assets[0]
        if method=="DELETE" and path=="/releases/assets/5":self.assets=[];return
        raise AssertionError((method,path))
class Tests(unittest.TestCase):
    def setUp(self):
        self.directory=tempfile.TemporaryDirectory();self.addCleanup(self.directory.cleanup)
        self.iso=Path(self.directory.name)/"Vetra-OS-0.18.6-Live-amd64.iso";self.iso.write_bytes(b"fixture exact bytes");self.api=Fake()
    def run_(self):
        m.deliver(self.api,sha='a'*40,image=self.iso,digest=hashlib.sha256(self.iso.read_bytes()).hexdigest())
    def test_exact_unchanged_retry_has_zero_writes(self):
        self.run_();self.assertEqual(len(self.api.writes),2);self.api.writes=[];self.run_();self.assertFalse(self.api.writes)
    def test_private_guard(self):
        self.api.private=False
        with self.assertRaises(RuntimeError):self.run_()
        self.assertFalse(self.api.writes)
    def test_reports_only_real_private_draft_url_and_exact_asset_id(self):
        with redirect_stdout(io.StringIO()) as out:self.run_()
        self.assertIn(self.api.release["html_url"],out.getvalue());self.assertNotIn("/releases/edit/",out.getvalue())
        self.assertIn(self.api.assets[0]["url"],out.getvalue());self.assertIn("release ID: 42",out.getvalue())
        self.api.release["html_url"]="https://example.invalid/releases/blah"
        with self.assertRaises(RuntimeError):self.run_()
        self.api.release["html_url"]=f"https://github.com/{m.REPO}/releases/tag/untagged-fixture"
        self.api.assets[0]["url"]=f"https://api.github.com/repos/{m.REPO}/releases/assets/7"
        with self.assertRaises(RuntimeError):self.run_()
    def test_existing_tag_targets_another_object(self):
        self.api.ref={"object":{"type":"commit","sha":"b"*40}}
        with self.assertRaises(RuntimeError):self.run_()
        self.assertFalse(self.api.writes)
    def test_published_release_never_modified(self):
        self.run_();self.api.writes=[];self.api.release["draft"]=False
        with self.assertRaises(RuntimeError):self.run_()
        self.assertFalse(self.api.writes)
    def test_same_commit_different_build_refused(self):
        self.run_();self.api.writes=[];self.iso.write_bytes(b"nondeterministic different ISO")
        with self.assertRaises(RuntimeError):self.run_()
        self.assertFalse(self.api.writes)
    def test_server_digest_mismatch_never_publishes_or_overwrites(self):
        self.api.bad_digest=True
        with self.assertRaises(RuntimeError):self.run_()
        self.api.writes=[];self.api.bad_digest=False
        with self.assertRaises(RuntimeError):self.run_()
        self.assertFalse(self.api.writes)
    def test_incomplete_upload_recovers_only_same_automation_placeholder(self):
        self.run_();self.api.assets[0].update(state="starter",size=0);self.api.writes=[];self.run_()
        self.assertEqual([x[0] for x in self.api.writes],["DELETE","POST"])
        self.api.assets[0].update(state="starter",size=0,uploader={"login":"somebody"});self.api.writes=[]
        with self.assertRaises(RuntimeError):self.run_()
        self.assertFalse(self.api.writes)
if __name__=='__main__':unittest.main()
