import os
import tempfile
import threading
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from katrain.core.game import KaTrainSGF
from katrain.gui import database
from katrain.gui.game_archive import (
    capture_game,
    saved_game_detail,
    saved_game_review,
    saved_game_snapshot,
    saved_game_variation,
)
from katrain.gui.game_snapshot import SnapshotError


class FakeGame:
    def __init__(self, root, game_id, sgf_filename=""):
        self.root = root
        self.game_id = game_id
        self.sgf_filename = sgf_filename
        self._lock = threading.Lock()
        self.current_node = root
        self.insert_mode = False
        self.katrain = None

    def set_current_node(self, node):
        self.current_node = node


class GameArchiveTest(unittest.TestCase):
    def setUp(self):
        self.tempdir = tempfile.TemporaryDirectory()
        self.db_patch = patch.object(database, "_DB_PATH", os.path.join(self.tempdir.name, "test.db"))
        self.db_patch.start()
        database.init_db()

    def tearDown(self):
        self.db_patch.stop()
        self.tempdir.cleanup()

    def make_game(self):
        root = KaTrainSGF.parse_sgf(
            "(;GM[1]FF[4]SZ[9]KM[6.5]RU[chinese]DT[2026-11-29]PB[黑方]PW[白方];B[aa];W[ba];B[ca];W[];B[bb])"
        )
        return SimpleNamespace(root=root, game_id="archive-test", _lock=threading.Lock(), katrain=None, sgf_filename="")

    def test_save_both_players_and_update_without_duplicates(self):
        game = self.make_game()
        first = capture_game(game)
        self.assertTrue(first["ok"])
        self.assertEqual(first["saved"], ["黑方", "白方"])
        self.assertEqual(first["total_moves"], 5)
        self.assertEqual(first["analyzed_moves"], 0)
        self.assertEqual(len(database.list_players()), 2)
        second = capture_game(game)
        self.assertEqual(len(database.list_players()), 2)
        self.assertTrue(all(player["total_games"] == 1 for player in database.list_players()))
        self.assertEqual(first["signature"], second["signature"])

        analysis = {
            "moves": {"A9": {"move": "A9", "order": 0, "visits": 20, "winrate": 0.6, "scoreLead": 2, "pv": ["A9"]}},
            "root": {"winrate": 0.6, "visits": 20, "scoreLead": 2},
            "ownership": [0.0] * 81,
            "policy": [0.0] * 82,
            "completed": True,
        }
        game.root.analysis = analysis
        game.root.children[0].analysis = analysis
        updated = capture_game(game)
        self.assertNotEqual(first["signature"], updated["signature"])
        records = database.get_player(database.upsert_player("黑方"))["games"]
        self.assertEqual(records[0]["analyzed_moves"], 1)
        self.assertEqual(records[0]["estimated_elo"] > 0, True)

    def test_final_position_snapshot_and_independent_variation(self):
        game = self.make_game()
        result = capture_game(game)
        record_id = result["record_ids"][0]
        detail = saved_game_detail(record_id)
        self.assertTrue(detail["has_review"])
        self.assertEqual(detail["black_name"], "黑方")
        self.assertEqual(detail["board_size"], [9, 9])
        self.assertEqual(detail["final_position"]["last_move"]["gtp"], "B8")
        self.assertEqual(sum(bool(stone) for row in detail["final_position"]["board"] for stone in row), 3)
        self.assertEqual(saved_game_snapshot(record_id, 0)["position"]["board"], [[None] * 9 for _ in range(9)])
        self.assertEqual(saved_game_snapshot(record_id, 5)["position"]["last_move"]["gtp"], "B8")
        variation = saved_game_variation(record_id, 0, ["C3", "D4"])
        self.assertEqual(variation["moves"], ["C3", "D4"])
        self.assertEqual(len(variation["steps"]), 2)
        self.assertEqual(saved_game_snapshot(record_id, 0)["position"]["board"], [[None] * 9 for _ in range(9)])
        with self.assertRaises(SnapshotError):
            saved_game_snapshot(record_id, 6)

    def test_saved_ownership_survives_sgf_position_correction(self):
        game = self.make_game()
        game.root.analysis = {
            "moves": {}, "root": {"winrate": 0.5, "visits": 10},
            "ownership": [0.8] * 81, "policy": None, "completed": True,
        }
        record_id = capture_game(game)["record_ids"][0]
        saved = saved_game_snapshot(record_id, 0)
        self.assertEqual(saved["position"]["ownership"], [0.8] * 81)
        self.assertTrue(saved["position"]["ownership_exact"])
        review = saved_game_review(record_id)
        self.assertEqual(review["snapshots"][0]["position"]["ownership"], [0.8] * 81)
        self.assertTrue(review["snapshots"][0]["position"]["ownership_exact"])

    def test_non_move_nodes_do_not_shift_review_depth(self):
        from katrain.gui.game_snapshot import build_snapshot

        game = self.make_game()
        game.root = KaTrainSGF.parse_sgf(
            "(;GM[1]FF[4]SZ[9]KM[6.5]RU[chinese]PB[黑方]PW[白方]"
            ";B[aa];C[黑棋后的注释];W[bb];B[cc];C[终局注释])"
        )
        result = capture_game(game)
        self.assertEqual(result["total_moves"], 3)
        record_id = result["record_ids"][0]
        self.assertEqual(saved_game_detail(record_id)["total_moves"], 3)
        for depth, move in [(0, None), (1, "A9"), (2, "B8"), (3, "C7")]:
            saved = saved_game_snapshot(record_id, depth)
            live = build_snapshot(game, depth)
            archived = next(item for item in database.get_game_archive(record_id)["review"]["snapshots"] if item["depth"] == depth)
            self.assertEqual(archived["position"], live["position"], f"第 {depth} 手原始归档局面不一致")
            self.assertEqual(saved["depth"], depth)
            self.assertEqual(saved["total_moves"], 3)
            self.assertEqual(saved["position"], live["position"], f"第 {depth} 手局面不一致")
            self.assertEqual(saved["position"]["last_move"]["gtp"] if move else None, move)
        self.assertEqual(saved_game_detail(record_id)["final_position"]["last_move"]["gtp"], "C7")
        with self.assertRaises(SnapshotError):
            saved_game_snapshot(record_id, 4)

    def test_legacy_archive_is_corrected_from_sgf(self):
        import json

        game = self.make_game()
        game.root = KaTrainSGF.parse_sgf(
            "(;GM[1]FF[4]SZ[9]PB[黑方]PW[白方];B[aa];C[注释];W[bb];B[cc])"
        )
        record_id = capture_game(game)["record_ids"][0]
        archive = database.get_game_archive(record_id)
        review = archive["review"]
        empty_position = review["snapshots"][0]["position"]
        for snapshot in review["snapshots"]:
            snapshot["position"] = empty_position
        review["total_moves"] = len(review["snapshots"]) - 1
        with database._conn() as db:
            db.execute(
                "UPDATE game_records SET review_data=?, total_moves=? WHERE id=?",
                (json.dumps(review), review["total_moves"], record_id),
            )
        detail = saved_game_detail(record_id)
        self.assertEqual(detail["total_moves"], 3)
        self.assertEqual(detail["final_position"]["last_move"]["gtp"], "C7")
        first = saved_game_snapshot(record_id, 1)
        self.assertEqual(first["total_moves"], 3)
        self.assertEqual(first["position"]["last_move"]["gtp"], "A9")
        self.assertEqual(sum(bool(stone) for row in first["position"]["board"] for stone in row), 1)
        review = saved_game_review(record_id)
        self.assertEqual(review["total_moves"], 3)
        self.assertEqual(review["snapshots"][1]["position"]["last_move"]["gtp"], "A9")

    def test_internal_names_are_not_saved(self):
        game = self.make_game()
        game.root.properties["PB"] = ["人工智能 (KataGo)" + database.SGF_INTERNAL_COMMENTS_MARKER]
        result = capture_game(game)
        self.assertTrue(result["ok"])
        self.assertEqual(result["saved"], ["白方"])
        players = database.list_players()
        self.assertEqual([player["name"] for player in players], ["白方"])

    def test_old_database_is_migrated(self):
        import sqlite3
        path = os.path.join(self.tempdir.name, "old.db")
        connection = sqlite3.connect(path)
        with connection:
            connection.execute("CREATE TABLE game_records (id INTEGER PRIMARY KEY, player_id INTEGER, sgf_filename TEXT)")
        connection.close()
        with patch.object(database, "_DB_PATH", path):
            database.init_db()
            with database._conn() as db:
                columns = {row["name"] for row in db.execute("PRAGMA table_info(game_records)")}
            self.assertIn("review_data", columns)
            self.assertIn("sgf_data", columns)

    def test_auto_saver_persists_and_caches_signature(self):
        from katrain.gui.game_archive import GameAutoSaver, _mainline, _signature

        game = self.make_game()
        saver = GameAutoSaver(SimpleNamespace(game=game))
        signature = _signature(game, _mainline(game))
        saver._persist(game, signature)
        status = saver.status()
        self.assertTrue(status["ok"])
        self.assertFalse(status["busy"])
        self.assertEqual(status["saved"], ["黑方", "白方"])
        self.assertEqual(saver.save_now()["record_ids"], status["record_ids"])
        self.assertEqual(len(database.get_player(database.upsert_player("黑方"))["games"]), 1)

    def test_auto_saver_start_uses_kivy_clock(self):
        from katrain.gui import api_server

        game = self.make_game()
        timer = SimpleNamespace(cancel=lambda: None)
        with patch.object(api_server, "_auto_saver", None), \
                patch("kivy.clock.Clock.schedule_interval", return_value=timer) as interval, \
                patch("kivy.clock.Clock.schedule_once") as once:
            api_server.start_archive(SimpleNamespace(game=game))
            interval.assert_called_once()
            once.assert_called_once()
            api_server._auto_saver.stop()
            self.assertIsNone(api_server._auto_saver._timer)

    def test_delete_removes_both_records_and_updates_counts(self):
        first = capture_game(self.make_game())
        other = self.make_game()
        other.game_id = "other-game"
        second = capture_game(other)
        deleted = database.delete_game_records(first["record_ids"][0])
        self.assertEqual(set(deleted["record_ids"]), set(first["record_ids"]))
        self.assertEqual({player["total_games"] for player in database.list_players()}, {1})
        self.assertIsNone(database.get_game_record(first["record_ids"][0]))
        self.assertIsNotNone(database.get_game_record(second["record_ids"][0]))
        database.delete_game_records(second["record_ids"][1])
        self.assertEqual(database.list_players(), [])
        self.assertIsNone(database.delete_game_records(second["record_ids"][1]))

    def test_delete_empty_legacy_rows_never_matches_unrelated_games(self):
        first = capture_game(self.make_game())
        other = self.make_game()
        other.game_id = "legacy-other"
        second = capture_game(other)
        with database._conn() as db:
            db.execute(
                "UPDATE game_records SET sgf_filename='', sgf_data='', black_name='', white_name='', review_data=''"
            )
        database.delete_game_records(first["record_ids"][0])
        with database._conn() as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM game_records").fetchone()[0], 3)
        self.assertIsNotNone(database.get_game_record(first["record_ids"][1]))
        self.assertIsNotNone(database.get_game_record(second["record_ids"][0]))
        self.assertIsNotNone(database.get_game_record(second["record_ids"][1]))

    def test_concurrent_delete_does_not_restore_suppression(self):
        from concurrent.futures import ThreadPoolExecutor
        from fastapi.testclient import TestClient
        from katrain.gui import api_server
        from katrain.gui.game_archive import GameAutoSaver
        from katrain.gui.history_analysis import HistoryAnalysisManager

        game = self.make_game()
        holder = SimpleNamespace(game=game)
        saver = GameAutoSaver(holder)
        saved = saver.save_now()
        manager = HistoryAnalysisManager(holder)
        with patch.object(api_server, "_katrain", holder), \
                patch.object(api_server, "_auto_saver", saver), \
                patch.object(api_server, "_history_analysis", manager):
            client = TestClient(api_server.build_app())
            with ThreadPoolExecutor(max_workers=2) as pool:
                futures = [pool.submit(client.delete, f"/api/players/games/{saved['record_ids'][0]}") for _ in range(2)]
                statuses = sorted(future.result().status_code for future in futures)
            self.assertEqual(statuses, [200, 404])
        self.assertFalse(saver.save_now()["ok"])
        with database._conn() as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM game_records").fetchone()[0], 0)

    def test_http_delete_failure_restores_analysis_and_autosave(self):
        import sqlite3
        from fastapi.testclient import TestClient
        from katrain.gui import api_server
        from katrain.gui.game_archive import GameAutoSaver
        from katrain.gui.history_analysis import HistoryAnalysisManager

        game = self.make_game()
        holder = SimpleNamespace(game=game)
        saver = GameAutoSaver(holder)
        saved = saver.save_now()
        manager = HistoryAnalysisManager(holder)
        with patch.object(api_server, "_katrain", holder), \
                patch.object(api_server, "_auto_saver", saver), \
                patch.object(api_server, "_history_analysis", manager), \
                patch.object(database, "delete_game_records", side_effect=sqlite3.OperationalError("database is locked")):
            client = TestClient(api_server.build_app(), raise_server_exceptions=False)
            response = client.delete(f"/api/players/games/{saved['record_ids'][0]}")
            self.assertEqual(response.status_code, 500)
            self.assertEqual(client.get(f"/api/players/games/{saved['record_ids'][0]}").status_code, 200)
            self.assertIsNotNone(manager._session(saved["record_ids"][0]))
            self.assertTrue(saver.save_now()["ok"])

    def test_delete_does_not_remove_another_game_with_same_filename(self):
        first = self.make_game()
        first.sgf_filename = "shared.sgf"
        first_result = capture_game(first)
        second = self.make_game()
        second.sgf_filename = "shared.sgf"
        second.root.properties["PB"] = ["另一黑方"]
        second.root.properties["PW"] = ["另一白方"]
        capture_game(second)
        database.delete_game_records(first_result["record_ids"][0])
        self.assertEqual(database.get_player(database.upsert_player("另一黑方"))["player"]["total_games"], 1)
        self.assertEqual(len(database.get_player(database.upsert_player("另一白方"))["games"]), 1)
        self.assertNotIn("黑方", [player["name"] for player in database.list_players()])

    def test_delete_also_removes_duplicate_garbage_rows(self):
        result = capture_game(self.make_game())
        with database._conn() as db:
            columns = [row["name"] for row in db.execute("PRAGMA table_info(game_records)") if row["name"] != "id"]
            names = ",".join(columns)
            sql = f"INSERT INTO game_records ({names}) SELECT {names} FROM game_records WHERE id=?"
            for record_id in result["record_ids"]:
                db.execute(sql, (record_id,))
            self.assertEqual(db.execute("SELECT COUNT(*) FROM game_records").fetchone()[0], 4)
        deleted = database.delete_game_records(result["record_ids"][0])
        self.assertEqual(len(deleted["record_ids"]), 4)
        with database._conn() as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM game_records").fetchone()[0], 0)

    def test_deleted_current_game_is_not_resaved_until_a_new_game_is_loaded(self):
        from katrain.gui.game_archive import GameAutoSaver

        game = self.make_game()
        holder = SimpleNamespace(game=game)
        saver = GameAutoSaver(holder)
        saved = saver.save_now()
        record = database.get_game_record(saved["record_ids"][0])
        token = saver.forget_records(saved["record_ids"], record["sgf_filename"])
        database.delete_game_records(record["id"])
        self.assertFalse(saver.save_now()["ok"])
        game.root.properties["PB"] = ["新黑方"]
        saver._persist(game, None)
        saver._tick()
        with database._conn() as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM game_records").fetchone()[0], 0)
        replacement = self.make_game()
        replacement.game_id = "replacement"
        holder.game = replacement
        changed = saver.save_now()
        self.assertTrue(changed["ok"])
        self.assertEqual(changed["saved"], ["黑方", "白方"])
        holder.game = game
        saver.unforget_records(token)
        self.assertTrue(saver.save_now()["ok"])

    def test_http_delete_removes_archive_pair(self):
        from fastapi.testclient import TestClient
        from katrain.gui import api_server

        result = capture_game(self.make_game())
        with patch.object(api_server, "_katrain", None):
            client = TestClient(api_server.build_app())
            response = client.delete(f"/api/players/games/{result['record_ids'][0]}")
            self.assertEqual(response.status_code, 200)
            self.assertEqual(set(response.json()["record_ids"]), set(result["record_ids"]))
            self.assertEqual(client.get(f"/api/players/games/{result['record_ids'][0]}").status_code, 404)
            self.assertEqual(client.get("/api/players").json(), [])
            self.assertEqual(client.delete(f"/api/players/games/{result['record_ids'][0]}").status_code, 404)

    def test_http_history_navigation_loads_once_and_skips_auto_save(self):
        from fastapi.testclient import TestClient
        from katrain.gui import api_server
        from katrain.gui.game_archive import GameAutoSaver

        result = capture_game(self.make_game())
        record_id = result["record_ids"][0]
        current = FakeGame(KaTrainSGF.parse_sgf("(;GM[1]FF[4]SZ[9];B[dd])"), "current")
        holder = SimpleNamespace(game=current, _web_review_until=0, update_state=lambda **kwargs: None)
        loaded = []

        def do_new_game(move_tree, analyze_fast=False, sgf_filename=None):
            loaded.append((move_tree, analyze_fast, sgf_filename))
            holder.game = FakeGame(move_tree, f"loaded-{len(loaded)}", sgf_filename)

        holder._do_new_game = do_new_game
        with patch.object(api_server, "_katrain", holder), \
                patch("kivy.clock.Clock.schedule_once", side_effect=lambda callback, _dt: callback(0)):
            client = TestClient(api_server.build_app())
            first = client.post("/api/game/navigate", json={"record_id": record_id, "depth": 2})
            self.assertEqual(first.status_code, 200)
            self.assertTrue(first.json()["ok"])
            self.assertEqual(first.json()["depth"], 2)
            self.assertTrue(first.json()["history"])
            self.assertEqual(first.json()["record_id"], record_id)
            self.assertEqual(holder.game.archive_record_id, record_id)
            self.assertTrue(holder.game.suppress_auto_save)
            self.assertEqual(holder.game.current_node.move.gtp(), "B9")

            second = client.post("/api/game/navigate", json={"record_id": record_id, "depth": 4})
            self.assertTrue(second.json()["ok"])
            self.assertEqual(second.json()["depth"], 4)
            self.assertEqual(len(loaded), 1)

            invalid = client.post("/api/game/navigate", json={"record_id": record_id, "depth": 99})
            self.assertFalse(invalid.json()["ok"])
            self.assertEqual(invalid.json()["status"], "invalid_depth")
            self.assertEqual(holder.game.current_node.depth, 4)
            self.assertEqual(len(loaded), 1)

            missing = client.post("/api/game/navigate", json={"record_id": 99999, "depth": 0})
            self.assertFalse(missing.json()["ok"])
            self.assertEqual(missing.json()["status"], "record_not_found")
            self.assertEqual(len(loaded), 1)

        saver = GameAutoSaver(holder)
        with patch.object(saver, "_persist") as persist:
            saver._tick()
            persist.assert_not_called()

    def test_http_live_snapshot_uses_current_branch_and_archive_id(self):
        from fastapi.testclient import TestClient
        from katrain.gui import api_server

        root = KaTrainSGF.parse_sgf("(;GM[1]FF[4]SZ[9];B[aa](;W[bb];B[cc])(;W[dd]))")
        current = FakeGame(root, "live-game")
        current.current_node = root.children[0].children[1]
        current.archive_record_id = 7
        holder = SimpleNamespace(game=current)
        with patch.object(api_server, "_katrain", holder):
            client = TestClient(api_server.build_app())
            response = client.get("/api/game/live-snapshot")
            current_response = client.get("/api/game/current")
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["live"])
        self.assertEqual(response.json()["archive_record_id"], 7)
        self.assertEqual(response.json()["depth"], 2)
        self.assertEqual(response.json()["position"]["last_move"]["gtp"], current.current_node.move.gtp())
        self.assertEqual(current_response.json()["archive_record_id"], 7)

    def test_http_history_navigation_rejects_stale_callback(self):
        from concurrent.futures import ThreadPoolExecutor
        from fastapi.testclient import TestClient
        from katrain.gui import api_server

        result = capture_game(self.make_game())
        current = FakeGame(KaTrainSGF.parse_sgf("(;GM[1]FF[4]SZ[9];B[dd])"), "current")
        holder = SimpleNamespace(game=current, _web_review_until=0, update_state=lambda **kwargs: None)
        scheduled = threading.Event()
        callbacks = []

        def schedule(callback, _dt):
            callbacks.append(callback)
            scheduled.set()

        with patch.object(api_server, "_katrain", holder), \
                patch("kivy.clock.Clock.schedule_once", side_effect=schedule):
            client = TestClient(api_server.build_app())
            with ThreadPoolExecutor(max_workers=1) as pool:
                future = pool.submit(
                    client.post,
                    "/api/game/navigate",
                    json={"record_id": result["record_ids"][0], "depth": 1},
                )
                self.assertTrue(scheduled.wait(1))
                api_server._navigation_sequence += 1
                callbacks[0](0)
                response = future.result(timeout=1)
        self.assertFalse(response.json()["ok"])
        self.assertEqual(response.json()["status"], "stale")
        self.assertIs(holder.game, current)
        self.assertEqual(current.current_node.depth, 0)

    def test_http_routes_and_sgf_download(self):
        from fastapi.testclient import TestClient
        from katrain.gui import api_server

        result = capture_game(self.make_game())
        with patch.object(api_server, "_katrain", None):
            app = api_server.build_app()
            client = TestClient(app)
            detail = client.get(f"/api/players/games/{result['record_ids'][0]}")
            self.assertEqual(detail.status_code, 200)
            self.assertEqual(detail.json()["final_position"]["last_move"]["gtp"], "B8")
            snapshot = client.get(f"/api/players/games/{result['record_ids'][0]}/snapshot?depth=2")
            self.assertEqual(snapshot.status_code, 200)
            self.assertEqual(snapshot.json()["depth"], 2)
            variation = client.get(f"/api/players/games/{result['record_ids'][0]}/variation?depth=1&moves=C3")
            self.assertEqual(variation.status_code, 200)
            self.assertEqual(variation.json()["moves"], ["C3"])
            sgf = client.get(f"/api/players/games/{result['record_ids'][0]}/sgf")
            self.assertEqual(sgf.status_code, 200)
            self.assertIn("PB[黑方]", sgf.text)
            self.assertIn("attachment", sgf.headers["content-disposition"])
            review = client.get(f"/api/players/games/{result['record_ids'][0]}/review")
            self.assertEqual(review.status_code, 200)
            self.assertEqual(review.json()["total_moves"], 5)
            self.assertEqual(review.json()["snapshots"][-1]["position"]["last_move"]["gtp"], "B8")
            self.assertEqual(client.get("/api/players/games/99999").status_code, 404)


if __name__ == "__main__":
    unittest.main()
