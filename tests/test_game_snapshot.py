import threading
import unittest
from types import SimpleNamespace

from katrain.core.game import KaTrainSGF
from katrain.core.sgf_parser import Move
from katrain.gui.game_snapshot import SnapshotError, build_current_snapshot, build_snapshot, build_variation_snapshot


def make_game(sgf, game_id="test-game"):
    root = KaTrainSGF.parse_sgf(sgf)
    return SimpleNamespace(root=root, game_id=game_id, _lock=threading.Lock(), katrain=None)


class GameSnapshotTest(unittest.TestCase):
    def test_capture_pass_and_root(self):
        game = make_game("(;GM[1]FF[4]SZ[9]KM[6.5]RU[chinese];B[aa];W[ba];B[ca];W[];B[bb])")
        root = build_snapshot(game, 0)
        self.assertEqual(root["board_size"], [9, 9])
        self.assertTrue(all(value is None for row in root["position"]["board"] for value in row))

        passed = build_snapshot(game, 4)
        self.assertEqual(passed["position"]["last_move"]["gtp"], "pass")
        self.assertIsNone(passed["position"]["last_move"]["x"])

        captured = build_snapshot(game, 5)
        self.assertEqual(captured["position"]["last_move"]["gtp"], "B8")
        self.assertEqual(captured["position"]["captured"]["W"], 1)
        self.assertFalse(any(value == "W" for row in captured["position"]["board"] for value in row))

    def test_rectangular_board_and_depth_validation(self):
        game = make_game("(;GM[1]FF[4]SZ[13:9]KM[6.5]RU[chinese];B[aa];W[bb])")
        snapshot = build_snapshot(game, 1)
        self.assertEqual(snapshot["board_size"], [13, 9])
        self.assertEqual(len(snapshot["position"]["board"]), 9)
        self.assertEqual(len(snapshot["position"]["board"][0]), 13)
        with self.assertRaises(SnapshotError) as caught:
            build_snapshot(game, 3)
        self.assertEqual(caught.exception.status_code, 422)

    def test_candidates_are_sorted_and_copied(self):
        game = make_game("(;GM[1]FF[4]SZ[9]KM[6.5]RU[chinese];B[aa])")
        game.root.analysis = {
            "moves": {
                "B2": {"move": "B2", "order": 1, "visits": 20, "scoreLead": 1.5, "winrate": 0.55, "winrateLost": -0.05, "pv": ["B2"]},
                "A1": {"move": "A1", "order": 0, "visits": 30, "scoreLead": 2.5, "winrate": 0.6, "pv": ["A1", "B2"]},
            },
            "root": {"scoreLead": 2.0, "winrate": 0.58, "visits": 50},
            "ownership": [0.9, -0.8] + [0.0] * 79,
            "policy": None,
            "completed": True,
        }
        snapshot = build_snapshot(game, 0)
        self.assertEqual(snapshot["position"]["ownership"][:2], [0.9, -0.8])
        candidates = snapshot["analysis"]["candidates"]
        self.assertEqual([item["move"] for item in candidates], ["A1", "B2"])
        self.assertEqual(snapshot["analysis"]["recommendation"]["move"], "A1")
        self.assertEqual(candidates[0]["winrate_pct"], 60.0)
        self.assertEqual(candidates[0]["winrate_pct_for_mover"], 60.0)
        self.assertEqual(candidates[0]["x"], 0)
        self.assertEqual(candidates[0]["y"], 0)
        self.assertEqual(candidates[1]["winrate_lost_pct"], -5.0)
        self.assertEqual(snapshot["next_move"]["gtp"], "A9")
        candidates[0]["pv"].append("C3")
        self.assertEqual(game.root.analysis["moves"]["A1"]["pv"], ["A1", "B2"])

    def test_white_candidate_uses_mover_perspective(self):
        game = make_game("(;GM[1]FF[4]SZ[9]KM[6.5]RU[chinese];B[aa];W[bb])")
        game.root.children[0].analysis = {
            "moves": {
                "C3": {"move": "C3", "order": 0, "visits": 30, "scoreLead": -2.5, "winrate": 0.4, "pv": ["C3"]},
            },
            "root": {"scoreLead": -2.0, "winrate": 0.42, "visits": 30},
            "ownership": None,
            "policy": None,
            "completed": True,
        }
        snapshot = build_snapshot(game, 1)
        candidate = snapshot["analysis"]["recommendation"]
        self.assertEqual(candidate["player"], "W")
        self.assertEqual(candidate["winrate_pct"], 40.0)
        self.assertEqual(candidate["winrate_pct_for_mover"], 60.0)
        self.assertEqual(candidate["score_lead_for_mover"], 2.5)

    def test_ownership_falls_back_to_parent(self):
        game = make_game("(;GM[1]FF[4]SZ[9]KM[6.5]RU[chinese];B[aa];W[bb])")
        ownership = [0.9, -0.8] + [0.0] * 79
        game.root.analysis = {"ownership": ownership, "root": None, "moves": {}, "completed": False}
        fallback = build_snapshot(game, 1)["position"]
        self.assertEqual(fallback["ownership"], ownership)
        self.assertFalse(fallback["ownership_exact"])
        game.root.analysis = {"ownership": None, "root": None, "moves": {}, "completed": False}
        game.root.children[0].analysis = {"ownership": ownership, "root": None, "moves": {}, "completed": False}
        missing = build_snapshot(game, 0)["position"]
        self.assertIsNone(missing["ownership"])
        self.assertFalse(missing["ownership_exact"])

    def test_variation_is_independent_and_validated(self):
        game = make_game("(;GM[1]FF[4]SZ[9]KM[6.5]RU[chinese];B[aa];W[bb])")
        original_children = len(game.root.children[0].children)
        variation = build_variation_snapshot(game, 1, ["C3", "D4"])
        self.assertEqual(variation["moves"], ["C3", "D4"])
        self.assertEqual(len(variation["steps"]), 2)
        self.assertEqual(variation["steps"][0]["move"]["gtp"], "C3")
        self.assertEqual(variation["steps"][0]["move"]["player"], "W")
        self.assertEqual(variation["steps"][1]["position"]["to_move"], "W")
        self.assertEqual(len(game.root.children[0].children), original_children)
        with self.assertRaises(SnapshotError):
            build_variation_snapshot(game, 1, ["A9"])

    def test_current_snapshot_follows_desktop_branch(self):
        game = make_game("(;GM[1]FF[4]SZ[9];B[aa](;W[bb];B[cc])(;W[dd]))")
        branch = game.root.children[0].children[1]
        game.current_node = branch
        game.archive_record_id = 15

        snapshot = build_current_snapshot(game)
        self.assertTrue(snapshot["live"])
        self.assertEqual(snapshot["archive_record_id"], 15)
        self.assertEqual(snapshot["depth"], 2)
        self.assertEqual(snapshot["total_moves"], 3)
        self.assertEqual(snapshot["position"]["last_move"]["gtp"], branch.move.gtp())
        self.assertEqual(snapshot["position"]["to_move"], "B")

        extended = branch.play(Move.from_gtp("E4", player="B"))
        extended = extended.play(Move.from_gtp("F4", player="W"))
        game.current_node = extended
        snapshot = build_current_snapshot(game)
        self.assertEqual(snapshot["depth"], 4)
        self.assertEqual(snapshot["total_moves"], 4)
        self.assertEqual(snapshot["position"]["last_move"]["gtp"], "F4")
        self.assertEqual(snapshot["position"]["to_move"], "B")

    def test_missing_game_and_empty_analysis(self):
        with self.assertRaises(SnapshotError) as caught:
            build_snapshot(None, 0)
        self.assertEqual(caught.exception.status_code, 404)
        snapshot = build_snapshot(make_game("(;GM[1]FF[4]SZ[9]RU[chinese])"), 0)
        self.assertEqual(snapshot["analysis"]["status"], "unavailable")
        self.assertIsNone(snapshot["analysis"]["recommendation"])


if __name__ == "__main__":
    unittest.main()
