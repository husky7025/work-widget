import unittest
from unittest.mock import Mock, patch
import harness


class ClockMemory(unittest.TestCase):
    def test_hidden_clock(self):
        w = Mock()
        w.clock = {"ss": (Mock(), 1)}
        w.cards = {"ss": Mock()}
        w.cal_on.return_value = False
        w.clock_vars = {"ss": Mock()}
        for visible in (False, True):
            w.clock_vars["ss"].get.return_value = visible
            harness.load().Widget.tick_now(w)
            self.assertEqual(w.cards["ss"].flip.called, visible)

    def test_frames(self):
        m = harness.load()
        try:
            m.load_pillow()
        except ImportError:
            self.skipTest("Pillow required for pixel comparison")
        for scale in (70, 85, 100, 120, 125, 150):
            with patch.object(m, "SC", scale / 100), patch.object(m, "_ok", True), \
                    patch.object(m.FlipCard, "W", round(46 * scale / 100)), \
                    patch.object(m.FlipCard, "H", round(32 * scale / 100)):
                archive = m.clock_archive()
                self.assertIsNotNone(archive)
                for key, labels in (("ss",["59","00","01"]), ("mi",["09","10"]),
                                    ("wk",["일","월"]), ("md",["2/29","3/1","12/31"])):
                    with patch.object(m, "_CLOCK", None):
                        ref = m.make_clock_card(Mock(), key)
                    with patch.object(m, "_CLOCK", archive):
                        card = m.make_clock_card(Mock(), key)
                        for a,b in zip(labels,labels[1:]):
                            card.cur = ref.cur = a
                            expected = [im.tobytes() for im in ref._frames(b)]
                            self.assertTrue(card._frames(b) == expected, (scale,key,a,b))
                archive.close()

