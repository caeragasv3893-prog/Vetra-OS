"""Tests deliberately never run a mutating package-manager subprocess."""
import contextlib, gzip, json, os, sys, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"live/base"),str(ROOT/"live/root/usr/local/share/vetra")]
import vetra_catalog as cat
import package_ops as ops

META="""Package: paintbox
Version: 1.0-1
Description: A tile painter
Section: graphics
Size: 1024
Installed-Size: 12
Tag: role::program,
 interface::graphical

Package: paintbox-data
Version: 1
Description: Data helper
Section: graphics
Tag: role::app-data, interface::graphical
"""
def fixture(installed=False):
    return "Inst paintbox (1.0 Debian:stable [amd64])\nConf paintbox (1.0 Debian:stable [amd64])\n"

class Packages(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.d=Path(self.temp.name);stack=contextlib.ExitStack();self.addCleanup(stack.close)
        self.mock=stack.enter_context
        for key,v in (("STATE",self.d/"var"),("SNAP",self.d/"apps.gz")): self.mock(patch.object(ops,key,v))
        with gzip.open(ops.SNAP,"wt") as f:json.dump({"apps":[["paintbox","Painter","graphics","1",100,2]]},f)
        self.mock(patch.object(ops,"indexes",return_value=True))
        self.output=self.mock(patch.object(ops,"output",side_effect=lambda cmd:"Package: paintbox\n" if cmd[0].endswith("apt-cache") else fixture()))
        self.write=self.mock(patch.object(ops.sp,"call",side_effect=AssertionError("unexpected command")))
    def privilege(self):
        self.mock(patch.object(ops,"target",return_value=True));self.mock(patch.object(ops.os,"geteuid",return_value=0))
    def _audit(self,dp,apt):
        from subprocess import CompletedProcess
        self.mock(patch.object(ops.sp,"run",side_effect=[CompletedProcess([],x,y,z) for x,y,z in (dp,apt)]))
        return ops.check()
    def test_simulation_and_access_warning_are_partial(self):
        data=self._audit((0,"",""),(0,"NOTE: This is only a simulation.\n","W: Unable to read /etc/apt/apt.conf.d/ - Permission denied"))
        self.assertEqual(data["state"],"partial")
        self.assertTrue(data["restricted"])
        self.assertIn("Permission denied",data["apt"])
    def test_clean_dry_run_does_not_certify_system(self):
        data=self._audit((0,"",""),(0,"Reading package lists...",""))
        self.assertEqual(data["state"],"partial")
        self.assertFalse(data["restricted"])
    def test_real_dpkg_issue_remains_actionable(self):
        data=self._audit((0,"Package foo is unpacked but not configured.",""),(0,"Reading package lists...",""))
        self.assertEqual(data["state"],"issues")
    def test_records(self):
        rows=[cat.summarize(r) for r in cat.records(META.splitlines())]
        self.assertEqual(rows,[["paintbox","A tile painter","graphics","1.0-1",1024,12],None])
    def test_dpkg_state(self):
        self.output.side_effect=None;self.output.return_value="paintbox\tinstalled\t1.2\nold\tconfig-files\t1\n"
        self.assertEqual(ops.installed(),{"paintbox":"1.2"})
    def test_catalog(self):
        self.mock(patch.object(ops,"installed",return_value={"paintbox":"1.2"}))
        self.assertEqual(ops.catalog()["installed"],{"paintbox":"1.2"})
        self.assertEqual(ops.catalog()["apps"][0][0],"paintbox")
    def test_names_are_not_shell_or_apt_options(self):
        for s in ["-o","foo-","foo+","../foo","pkg:amd64","a b","a;z","é"]:
            with self.subTest(s=s),self.assertRaises(ValueError):ops.operation_args("install",s)
    def test_unknown_exact_name_rejected(self):
        with self.assertRaises(RuntimeError):ops.plan("install","different")
        self.output.side_effect=lambda _:"Package: paintbox-extra\n"
        with self.assertRaises(ValueError):ops.plan("install","paintbox")
    def test_no_indexes(self):
        self.mock(patch.object(ops,"indexes",return_value=False))
        with self.assertRaises(RuntimeError):ops.plan("upgrade")
    def test_cannot_remove_os_packages(self):
        with self.assertRaises(RuntimeError):ops.plan("remove","init")
        m=ops.STATE/"managed";m.mkdir(parents=True);(m/"paintbox").touch()
        self.output.side_effect=lambda _:"Remv paintbox [1]\nRemv dependent [1]\n"
        with self.assertRaises(RuntimeError):ops.plan("remove","paintbox")
    def test_no_removals_on_repair_or_upgrade(self):
        self.output.side_effect=lambda _:"Remv essential [1]\n"
        for action in ("upgrade","repair"):
            with self.assertRaises(RuntimeError):ops.plan(action)
    def test_wrong_os_and_unprivileged_never_apply(self):
        self.mock(patch.object(ops,"target",return_value=False))
        with self.assertRaises(RuntimeError):ops.apply("sync","","")
        with patch.object(ops,"target",return_value=True),patch.object(ops.os,"geteuid",return_value=1000):
            with self.assertRaises(RuntimeError):ops.apply("sync","","")
        self.write.assert_not_called()
    def test_stale_plan_refused(self):
        self.privilege()
        review=ops.plan("install","paintbox")
        self.output.side_effect=lambda cmd:"Package: paintbox\n" if cmd[0].endswith("apt-cache") else "Inst paintbox (2.0 Debian)\n"
        with self.assertRaises(RuntimeError):ops.apply("install","paintbox",review["seal"])
        self.assertFalse((ops.STATE/"before-last.tsv").exists());self.write.assert_not_called()
    def test_simulation_then_install_mocked_and_verified(self):
        self.privilege();plan=ops.plan("install","paintbox")
        self.mock(patch.object(ops,"installed",side_effect=[{"os":"2"},{"os":"2","paintbox":"1"}]))
        self.write.side_effect=None;self.write.return_value=0
        self.assertEqual(ops.apply("install","paintbox",plan["seal"]),0)
        self.assertTrue((ops.STATE/"managed/paintbox").exists())
        self.assertEqual((ops.STATE/"before-last.tsv").read_text(),"os\t2\n")
        args,kw=self.write.call_args;self.assertIn("--no-remove",args[0])
        self.assertIn("APT::Get::AllowUnauthenticated=false",args[0])
        self.assertEqual(args[0][-2:],["--","paintbox"])
    def test_backend_failure_not_marked_installed(self):
        self.privilege();p=ops.plan("install","paintbox");self.mock(patch.object(ops,"installed",return_value={}))
        self.write.side_effect=None;self.write.return_value=100
        self.assertEqual(ops.apply("install","paintbox",p["seal"]),100)
        self.assertFalse((ops.STATE/"managed/paintbox").exists())
    def test_sync_failure_not_cached(self):
        self.privilege();self.write.side_effect=None;self.write.return_value=100
        self.assertEqual(ops.apply("sync","",""),100);self.assertEqual(self.write.call_count,1)
if __name__=="__main__":unittest.main()
