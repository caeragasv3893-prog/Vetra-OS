"""Artwork-only regression tests. No account data, hardware or network calls."""
import sys
import unittest
from pathlib import Path
from PyQt6.QtCore import QByteArray
from PyQt6.QtSvg import QSvgRenderer
from PyQt6.QtWidgets import QApplication
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'live/root/usr/local/share/vetra'))
from art import cached_icon, tile_art
from system_tiles import PIGMENTS

class Identity(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app=QApplication.instance() or QApplication(['qa'])

    def test_all_application_tiles_are_valid_vector_enamel_in_both_palettes(self):
        for role in PIGMENTS:
            variants=[]
            for ink in ('#18232b','#f2f4f6'):
                with self.subTest(role=role,ink=ink):
                    tile=tile_art(role,ink,12)
                    svg=QByteArray(('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 40 40">'+tile+'</svg>').encode())
                    self.assertTrue(QSvgRenderer(svg).isValid())
                    pix=cached_icon(role,True,ink,12).pixmap(104,104)
                    image=pix.toImage()
                    self.assertEqual(image.pixelColor(0,0).alpha(),0)
                    if role=='trash':
                        # A glass wastebasket is not painted on an opaque tile.
                        self.assertGreater(image.pixelColor(52,52).alpha(),85)
                        self.assertLess(image.pixelColor(52,52).alpha(),230)
                    else:self.assertGreater(image.pixelColor(52,52).alpha(),245)
                    variants.append(tile)
            self.assertNotEqual(*variants)

    def test_documents_and_file_manager_dont_share_the_object_icon(self):
        one=cached_icon('files',False,'#172029').pixmap(80,80).toImage()
        two=cached_icon('files',True,'#172029').pixmap(80,80).toImage()
        self.assertNotEqual(one,two)
        self.assertNotEqual(tile_art('agenda','#172029',1),tile_art('agenda','#172029',28))
