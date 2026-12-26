"""Offline permission matrix. Run with QT_QPA_PLATFORM=offscreen."""
import unittest
from unittest.mock import patch
from PyQt6.QtWidgets import QApplication
from .panel import WindowPicker
from .engine import GuideError

class Picker(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app=QApplication.instance() or QApplication([])

    @patch('guide.panel.native')
    def test_access_modes(self,bridge):
        for screen,control in [(False,False),(False,True),(True,False),(True,True)]:
            with self.subTest(screen=screen,control=control):
                w=dict(owner='Fixture',title='',id=655,pid=11,bundle='fixture',bounds=[0,0,465,276])
                def answer(op):
                    if op=='permissions':
                        return dict(screen=screen,control=control)
                    self.assertEqual(op,'windows')
                    self.assertTrue(screen or control)
                    return dict(windows=[w])
                bridge.side_effect=answer
                dlg=WindowPicker(None)
                self.assertEqual(dlg.use.isEnabled(),screen or control)
                self.assertEqual(dlg.access['screen'][2].isHidden(),screen)
                self.assertEqual(dlg.access['control'][2].isHidden(),control)
                if screen or control:
                    self.assertEqual(dlg.windows.currentData(),w)
                dlg.deleteLater()

    @patch('guide.panel.native',side_effect=GuideError('Unavailable'))
    def test_unavailable(self,bridge):
        dlg=WindowPicker(None)
        self.assertEqual(dlg.tip.text(),'Unavailable')
        self.assertFalse(dlg.use.isEnabled())
        dlg.deleteLater()
