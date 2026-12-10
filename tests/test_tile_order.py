import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import harness


class Ev:
    def __init__(self, w, x, y):
        self.widget, self.x_root, self.y_root = w, x, y


class TileOrder(unittest.TestCase):
    def make(self, **st):
        self.W, self.w = harness.make(st)
        self.addCleanup(harness.close, self.w)
        return self.w

    def drag(self, w, a, b):
        w.root.update()
        bx, by = b.winfo_rootx() + 5, b.winfo_rooty() + 5
        ax, ay = a.winfo_rootx() + 5, a.winfo_rooty() + 5
        w.arr_press(Ev(a, ax, ay)); w.arr_move(Ev(a, bx, by)); w.arr_release(Ev(a, bx, by))

    def test_swap_buttons_and_persist(self):
        w = self.make()
        a, b = w.slot_tiles["portal"], w.slot_tiles["sanctn"]
        ca, cb = w.tile_cell(a), w.tile_cell(b)
        w.arrange_start()
        self.drag(w, a, b)
        self.assertEqual((w.tile_cell(a), w.tile_cell(b)), (cb, ca))
        saved = w.W if False else self.W.K.load_state()["tile_pos"]
        self.assertEqual(saved["slots"]["portal"], list(cb))
        w.arrange_stop()

    def test_swap_clock_cards(self):
        w = self.make()
        k = self.W.CLOCK_KEYS
        a, b = w.clock_tiles[k[0]], w.clock_tiles[k[-1]]
        w.arrange_start()
        self.drag(w, a, b)
        self.assertEqual(self.W.K.load_state()["tile_pos"]["clock"][0], k[-1])

    def test_no_cross_group_and_click_blocked(self):
        w = self.make()
        a, b = w.slot_tiles["portal"], w.clock_tiles[self.W.CLOCK_KEYS[0]]
        ca = w.tile_cell(a)
        w.arrange_start()
        self.drag(w, a, b)
        self.assertEqual(w.tile_cell(a), ca)
        w.click("portal")                      # 눌러도 아무 일 없음 (오류 없이 돌아온다)
        w.arrange_stop()

    def test_restore_and_reset(self):
        self.W, w = harness.make({})
        a, b = w.slot_tiles["portal"], w.slot_tiles["neis"]
        w.arrange_start(); self.drag(w, a, b); w.arrange_stop()
        pos = self.W.K.load_state()["tile_pos"]
        harness.close(w)
        W, w2 = harness.make({"tile_pos": pos})
        self.addCleanup(harness.close, w2)
        self.assertEqual(w2.tile_cell(w2.slot_tiles["portal"]), tuple(pos["slots"]["portal"]))
        w2.tile_order_reset()
        self.assertEqual(w2.tile_cell(w2.slot_tiles["portal"]), w2.slot_default["portal"])

    def test_bad_saved_is_ignored(self):
        w = self.make(tile_pos={"slots": {"portal": [9, 9]}, "clock": ["x"]})
        self.assertEqual(w.tile_cell(w.slot_tiles["portal"]), w.slot_default["portal"])


if __name__ == "__main__":
    unittest.main()
