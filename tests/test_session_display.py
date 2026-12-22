import sys
import subprocess
import unittest
from pathlib import Path
from unittest.mock import Mock

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"live/root/usr/local/share/vetra"))
from session_display import choose_mode, apply_for_guest

def query(current="1920x1200", preferred="1920x1200", name="Virtual-1", geometry=None, extra="", tail="",
          modes=("1920x1200","1920x1080","1280x800","1024x768","800x600","640x480")):
    geometry=geometry or current
    return (f"{name} connected primary {geometry}+0+0 {extra}(normal left inverted right x axis y axis)\n" +
            "".join("    %s 60.00%s%s 59.94\n"%(m,"*" if m==current else "","+" if m==preferred else "") for m in modes) + tail)

class DisplayPolicy(unittest.TestCase):
    def test_valid_modes_unchanged(self):
        for m in ("1920x1200","1920x1080","1280x800","1024x768","2560x1600","1080x1920","1366x768"):
            with self.subTest(m=m):self.assertIsNone(choose_mode("VirtualBox",query(m,"1920x1080",modes=(m,"800x600"))))
    def test_sixteen_by_ten_kept_even_when_fhd_preferred(self):
        self.assertIsNone(choose_mode("VirtualBox",query("1920x1200","1920x1080")))
    def test_small_guest_promoted_to_advertised_native(self):
        for product in ("VirtualBox","Standard PC (i440FX + PIIX, 1996)"):
            for mode in ("1920x1200","1920x1080","1280x800","1024x768"):
                with self.subTest(product=product,mode=mode):self.assertEqual(choose_mode(product,query("800x600",mode)),("Virtual-1",mode))
    def test_ambiguous_pref_or_missing_or_very_small_is_left_alone(self):
        for text in (query("640x480",None),query("640x480","800x600"),query("800x600").replace("1920x1080 60.00","1920x1080 60.00+")):
            with self.subTest(text=text):self.assertIsNone(choose_mode("VirtualBox",text))
    def test_multiple_outputs_or_disabled_not_enabled(self):
        self.assertIsNone(choose_mode("VirtualBox",query("800x600",tail="Virtual-2 connected (normal left inverted right x axis y axis)\n")))
        self.assertIsNone(choose_mode("VirtualBox","Virtual-1 connected (normal left inverted right x axis y axis)\n   1920x1200 60.00+\n"))
    def test_rotated_scaled_unsafe_names_not_changed(self):
        cases=[query("800x600",geometry="1600x1200"),query("800x600",extra="left "),query("800x600",name="--primary"),query("800x600",name="invalid/name")]
        for case in cases:self.assertIsNone(choose_mode("VirtualBox",case))
    def test_disconnected_outputs_do_not_hide_the_preference(self):
        self.assertEqual(choose_mode("VirtualBox",query("800x600",tail="Virtual-2 disconnected\n    2048x1536 60.00+\n")),("Virtual-1","1920x1200"))
    def test_tiny_mode_without_preferred_hint_does_not_guess_fhd(self):
        self.assertIsNone(choose_mode("VirtualBox",query("640x480",None)))
    def test_bare_metal_never_queries_or_alters(self):
        for product in ("ASUS Vivobook", "VMware Virtual Platform", "", "Unknown"):
            call=Mock(); self.assertFalse(apply_for_guest(product,call));call.assert_not_called()
    def test_ci_isolated_reference_mode(self):
        self.assertEqual(choose_mode("VetraCI",query()),("Virtual-1","1920x1080"))
        self.assertIsNone(choose_mode("VetraCI",query("1920x1080")))
    def test_host_resize_between_reads_is_not_overridden(self):
        cmd=Mock(side_effect=[query("800x600"),query("1920x1200")])
        self.assertFalse(apply_for_guest("VirtualBox",cmd));self.assertEqual(cmd.call_count,2)
    def test_fallback_command_never_alters_dpi_rate_or_transform(self):
        cmd=Mock(side_effect=[query("800x600"),query("800x600"),""])
        self.assertTrue(apply_for_guest("VirtualBox",cmd))
        self.assertEqual(cmd.call_args.args,("xrandr","--output","Virtual-1","--mode","1920x1200"))
    def test_failure_does_not_abort_session(self):
        for exc in (FileNotFoundError(), subprocess.TimeoutExpired("xrandr",1),subprocess.CalledProcessError(1,"xrandr")):
            self.assertFalse(apply_for_guest("VirtualBox",Mock(side_effect=exc)))
    def test_no_device_added_or_missing_active_mode(self):
        self.assertIsNone(choose_mode("VirtualBox",query("800x600").replace("*","")))
        self.assertIsNone(choose_mode("VirtualBox",query("800x600").replace("1920x1080 60.00","1920x1080 60.00*")))

if __name__=="__main__":unittest.main()
