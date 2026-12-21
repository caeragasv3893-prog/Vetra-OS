"""Private temporary HOME only. Exercises real filesystem work, never host user files."""
from pathlib import Path
import tempfile,unittest,os,stat,sys,threading,concurrent.futures,shutil,json
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"live/root/usr/local/share/vetra"))
from file_ops import Commands

class Cases(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory();self.addCleanup(temp.cleanup);self.external=Path(temp.name)
        self.home=self.external/"home";self.home.mkdir();self.a=self.home/"a";self.a.mkdir();self.b=self.home/"b";self.b.mkdir()
        self.desk=self.home/"Desktop";self.desk.mkdir()
        self.trash=self.home/".local/share/vetra/reciclagem";self.c=Commands(self.home,self.trash,self.desk)
        self.f=self.a/"doc.txt";self.f.write_text("original")
    def test_conflict_names_atomic_and_undo(self):
        (self.b/"doc.txt").write_text("first");(self.b/"doc (2).txt").symlink_to("missing")
        dst,=self.c.run("copy",[self.f],self.b);self.assertEqual(dst.name,"doc (3).txt")
        self.assertEqual(self.f.read_text(),dst.read_text())
        r,=self.c.undo();self.assertFalse(dst.exists());self.assertEqual((r/"item").read_text(),"original")
        back=self.c.restore(r);self.assertEqual(back,dst)
    def test_copy_cut_bulk_and_conflict_refuse(self):
        g=self.a/"g";g.write_text("two")
        self.assertEqual(len(self.c.run("move",[self.f,g],self.b)),2);self.assertFalse(self.f.exists())
        self.f.write_text("unrelated")
        with self.assertRaises(FileExistsError):self.c.undo()
        self.assertEqual(g.read_text(),"two");self.assertEqual(self.f.read_text(),"unrelated")
        self.f.unlink();self.c.undo();self.assertEqual(self.f.read_text(),"original")
    def test_nested_and_dangling_links_preserved_not_read(self):
        tomb=self.external/"out";tomb.write_text("outside")
        direct=self.a/"direct"; direct.symlink_to(tomb);broken=self.a/"dangling";broken.symlink_to("missing-elsewhere")
        c1,c2=self.c.run("copy",[direct,broken],self.b)
        self.assertEqual(os.readlink(c1),str(tomb));self.assertEqual(os.readlink(c2),"missing-elsewhere")
        out,=self.c.run("copy",[self.a],self.b);self.assertTrue((out/"direct").is_symlink())
        r,=self.c.run("trash",[direct]);self.assertEqual(tomb.read_text(),"outside");self.assertTrue(self.c.restore(r).is_symlink())
    def test_refuse_external_mutation_and_redirected_parent(self):
        far=self.external/"outside";far.mkdir();private=far/"test";private.write_text("untouched")
        pivot=self.a/"pivot";pivot.symlink_to(far)
        for act,args,folder in (("move",[pivot/"test"],self.b),("trash",[private],None),("copy",[self.f],pivot)):
            with self.subTest(act=act),self.assertRaises(ValueError):self.c.run(act,args,folder)
        self.assertEqual(private.read_text(),"untouched")
    def test_collision_names_dotted_directory(self):
        p=self.a/"archives.2026";p.mkdir()
        self.assertEqual(self.c.run("duplicate",[p])[0].name,"archives.2026 (2)")
    def test_no_self_or_descendants_even_aliases(self):
        alias=self.a/"self-link";alias.symlink_to(self.a)
        for dest in [self.a,alias]:
            with self.assertRaises(ValueError):self.c.run("copy",[self.a],dest)
        with self.assertRaises(ValueError):self.c.run("trash",[self.a,self.f])
        self.assertTrue(self.f.exists())
    def test_fifo_partial_cleanup_and_batch_undo(self):
        pipe=self.a/"pipe";os.mkfifo(pipe)
        with self.assertRaisesRegex(ValueError,"1 item"):self.c.run("copy",[self.f,pipe],self.b)
        self.assertEqual([p.name for p in self.b.iterdir()],["doc.txt"]);self.c.undo();self.assertFalse(list(self.b.iterdir()))
        with self.assertRaises(ValueError):self.c.run("copy",[self.a],self.b)
        self.assertFalse(list(self.b.iterdir()))
    def test_rename_noclobber_and_chain_undo(self):
        duplicate=self.c.run("duplicate",[self.f])[0];other=self.a/"other";other.write_text("other")
        with self.assertRaises(FileExistsError):self.c.run("rename",[duplicate],name="other")
        renamed,=self.c.run("rename",[duplicate],name="bespoke");self.assertEqual(renamed.read_text(),"original")
        self.c.undo();self.assertTrue(duplicate.exists());self.c.undo();self.assertFalse(duplicate.exists())
        self.assertEqual(other.read_text(),"other")
    def test_changed_copy_not_removed(self):
        cp=self.c.run("duplicate",[self.f])[0];cp.write_text("a new, real edit")
        with self.assertRaises(ValueError):self.c.undo()
        self.assertEqual(cp.read_text(),"a new, real edit")
    def test_changed_copy_with_same_timestamp_tick(self):
        # Reproduce the live guest's coarse timestamp granularity deterministically.
        import types
        real_lstat=Path.lstat
        def coarse(path):
            st=real_lstat(path)
            if not stat.S_ISREG(st.st_mode):return st
            return types.SimpleNamespace(st_dev=st.st_dev,st_ino=st.st_ino,
                st_mode=st.st_mode,st_ctime_ns=1,st_mtime_ns=1,st_size=st.st_size)
        with patch.object(Path,"lstat",coarse):
            cp,=self.c.run("duplicate",[self.f])
            cp.write_text("changed size")
            with self.assertRaises(ValueError):self.c.undo()
        self.assertEqual(cp.read_text(),"changed size")
    def test_restore_when_parent_missing_handles_duplicate(self):
        r=self.c.run("trash",[self.f])[0];self.a.rmdir()
        (self.desk/self.f.name).write_text("unrelated")
        new=self.c.restore(r);self.assertEqual(new,self.desk/"doc (2).txt");self.assertEqual(new.read_text(),"original")
    def test_restore_does_not_use_substituted_parent(self):
        record=self.c.run("trash",[self.f])[0];self.a.rmdir();self.a.symlink_to(self.b)
        with self.assertRaises(ValueError):self.c.restore(record)
        self.assertEqual((record/"item").read_text(),"original");self.assertFalse(list(self.b.iterdir()))
    def test_reject_bad_names_and_protected_system(self):
        d=self.home/"Documentos";d.mkdir()
        for name in ("..","..//bad","no\0way","line\nbreak"," "):
            with self.assertRaises(ValueError):self.c.run("new",folder=self.a,name=name)
        with self.assertRaises(ValueError):self.c.run("trash",[d]);self.assertTrue(d.exists())
    def test_store_corrupt_rows_are_skipped_not_followed(self):
        good=self.c.run("trash",[self.f])[0];self.assertEqual(stat.S_IMODE(good.stat().st_mode),0o700)
        bad=self.trash/("9"*32);bad.mkdir();(bad/"item").write_text("item")
        (bad/"source.json").symlink_to(good/"source.json");other=self.trash/("8"*32);other.symlink_to(good)
        self.assertEqual([r[2] for r in self.c.recycled()],[good])
        with self.assertRaises(OSError):self.c.restore(bad)
        with self.assertRaises(ValueError):self.c.restore(other)
    def test_atomic_concurrent_duplicate(self):
        def do(_):return Commands(self.home,self.trash,self.desk).run("copy",[self.f],self.b)[0]
        with concurrent.futures.ThreadPoolExecutor(4) as workers:out=list(workers.map(do,range(12)))
        self.assertEqual(len(set(out)),12);self.assertTrue(all(p.read_text()=="original" for p in out))
    def test_new_and_same_dir_move(self):
        d,=self.c.run("new",folder=self.a,name="novo");self.assertTrue(d.is_dir());self.c.undo();self.assertFalse(d.exists())
        self.assertEqual(self.c.run("move",[self.f],self.a),[])
    def test_zip_source_link_refused_and_no_partial_output(self):
        target=self.external/"outside";target.mkdir();(target/"outside.txt").write_text("outside")
        direct=self.a/"link";direct.symlink_to(target)
        for selection in ([direct],[self.f,direct],[self.a]):
            with self.assertRaises(ValueError):self.c.run("zip",selection)
        self.assertFalse(list(self.a.glob("*.zip")));self.assertFalse(list(self.home.glob("*.zip")))
        self.assertFalse(list(self.a.glob(".vetra-zip-*")))
    def test_zip_same_named_sources_and_no_overwrite_then_undo(self):
        import zipfile
        other=self.b/self.f.name;other.write_text("secondary")
        old=self.a/"doc.zip";old.write_text("keep")
        z,=self.c.run("zip",[self.f,other]);self.assertEqual(z.name,"doc (2).zip");self.assertEqual(old.read_text(),"keep")
        with zipfile.ZipFile(z) as doc:
            self.assertEqual(doc.read("doc.txt"),b"original");self.assertEqual(doc.read("doc (2).txt"),b"secondary")
        record,=self.c.undo();self.assertFalse(z.exists());self.assertEqual(self.c.restore(record),z)
    def test_zip_roundtrip_empty_dirs_and_regular_files(self):
        import zipfile
        (self.a/"empty").mkdir();out=self.c.run("zip",[self.a])[0]
        with zipfile.ZipFile(out) as z:
            self.assertEqual(z.read("a/doc.txt"),b"original");self.assertIn("a/empty/",z.namelist())
    def test_undo_move_will_not_follow_a_substituted_folder(self):
        dst=self.c.run("move",[self.f],self.b)[0]
        d=self.home/"elsewhere";d.mkdir();self.a.rmdir();self.a.symlink_to(d)
        with self.assertRaises(ValueError):self.c.undo()
        self.assertEqual(dst.read_text(),"original");self.assertFalse(list(d.iterdir()))
    def test_cross_volume_move_refused_keeps_original(self):
        import errno
        with patch("file_ops._rename",side_effect=OSError(errno.EXDEV,"different volumes")),self.assertRaises(OSError):
            self.c.run("move",[self.f],self.b)
        self.assertEqual(self.f.read_text(),"original");self.assertFalse(list(self.b.iterdir()))
if __name__=="__main__":unittest.main()
