"""By-name search tests. All paths are freshly created for this suite."""
import os,sys,tempfile,threading,unittest
from pathlib import Path
src=os.environ.get("VETRA_SRC")
if src:sys.path.insert(0,src)
else:sys.path.insert(0,str(Path(__file__).resolve().parents[2]/"live/root/usr/local/share/vetra"))
from explorer_search import walk_names
class Search(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
  self.root=Path(self.tmp.name)/"root";self.root.mkdir()
  p=self.root/"Notas";p.mkdir();(p/"Relatório do Rio.txt").write_text("only content is confidential",encoding="utf-8")
  (p/"Relatório de Lago.txt").touch();(p/".Relatório secreto.txt").touch()
  (self.root/"Álbum").mkdir();out=self.root.parent/"other";out.mkdir();(out/"Relatório de fora.txt").touch()
  (p/"Ligação").symlink_to(out,target_is_directory=True);(p/"loop").symlink_to(self.root,target_is_directory=True)
 def scan(self,q,kind="Todos",hidden=False,**kw):
  rows=[];end=[]
  walk_names(self.root,q,kind,hidden,threading.Event(),lambda k,v:rows.extend(v) if k=="rows" else end.append(v),**kw)
  return [r[0] for r in rows],end
 def test_accent_case_and_tokens(self):self.assertEqual(self.scan("RIO relatorio")[0],["Relatório do Rio.txt"])
 def test_never_reads_bodies(self):self.assertEqual(self.scan("confidential")[0],[])
 def test_hidden_and_symlinks(self):
  self.assertEqual(len(self.scan("RELATÓRIO")[0]),2)
  self.assertEqual(len(self.scan("relatorio",hidden=True)[0]),3)
  self.assertNotIn("Relatório de fora.txt",self.scan("fora",hidden=True)[0])
 def test_type_only(self):
  self.assertCountEqual(self.scan("","Pastas")[0],["Álbum","Notas"]);self.assertEqual(self.scan("","Imagens")[0],[])
 def test_limits(self):self.assertIn("Limite",self.scan("relatorio",limit=1)[1][0][2]);self.assertIn("Limite",self.scan("nunca",budget=1)[1][0][2])
 def test_cancel(self):
  e=threading.Event();e.set();msgs=[];walk_names(self.root,"test","Todos",False,e,lambda *x:msgs.append(x));self.assertEqual(msgs,[])
if __name__=="__main__":unittest.main()
