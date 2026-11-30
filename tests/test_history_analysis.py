import io
import json
import os
import queue
import tempfile
import threading
import time
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch
from weakref import WeakSet

from katrain.core.game import KaTrainSGF
from katrain.gui import database
from katrain.gui.game_archive import capture_game
from katrain.gui.game_snapshot import SnapshotError
from katrain.gui.history_analysis import HistoryAnalysisManager


class FakeEngine:
    def __init__(self, blocking=False):
        self.blocking = blocking
        self.node = None
        self.terminated = []
        self.alive = True
        self.options = {}

    def check_alive(self):
        return self.alive

    def request_analysis(self, node, callback, error_callback=None, **kwargs):
        self.node = node
        self.options = kwargs
        if self.blocking:
            return
        callback({
            "rootInfo": {"winrate": 0.61, "scoreLead": 2.5, "visits": 123},
            "moveInfos": [{
                "move": "J10", "order": 0, "winrate": 0.61, "scoreLead": 2.5,
                "visits": 123, "pv": ["J10", "Q16"],
            }],
            "ownership": [0.0] * 81,
            "policy": [0.0] * 82,
        }, False)

    def terminate_queries(self, only_for_node=None, lock=True):
        self.terminated.append(only_for_node)


class DelayedRequestEngine(FakeEngine):
    def __init__(self):
        super().__init__(blocking=True)
        self.entered = threading.Event()
        self.release = threading.Event()

    def request_analysis(self, node, callback, error_callback=None, **kwargs):
        self.node = node
        self.options = kwargs
        self.entered.set()
        self.release.wait(2)


class HistoryAnalysisTest(unittest.TestCase):
    def setUp(self):
        self.tempdir = tempfile.TemporaryDirectory()
        self.db_patch = patch.object(database, "_DB_PATH", os.path.join(self.tempdir.name, "test.db"))
        self.db_patch.start()
        database.init_db()
        root = KaTrainSGF.parse_sgf(
            "(;GM[1]FF[4]SZ[9]KM[6.5]RU[chinese]PB[黑方]PW[白方];B[aa])"
        )
        game = SimpleNamespace(root=root, game_id="saved", _lock=threading.Lock(), katrain=None, sgf_filename="")
        self.record_id = capture_game(game)["record_ids"][0]
        self.engine = FakeEngine()
        self.current_root = KaTrainSGF.parse_sgf("(;GM[1]FF[4]SZ[9];B[dd])")
        self.katrain = SimpleNamespace(
            game=SimpleNamespace(engines={"B": self.engine}, root=self.current_root),
            config=lambda key, default=None: default,
            log=lambda *args, **kwargs: None,
        )
        self.manager = HistoryAnalysisManager(self.katrain)

    def tearDown(self):
        self.db_patch.stop()
        self.tempdir.cleanup()

    def wait_for_job(self, job_id):
        deadline = time.time() + 5
        while time.time() < deadline:
            job = self.manager.status(job_id)
            if job["status"] in {"complete", "error", "cancelled"}:
                return job
            time.sleep(0.01)
        self.fail("分析任务等待超时")

    def test_analyzes_saved_position_without_touching_current_game(self):
        job = self.wait_for_job(self.manager.submit(self.record_id, 0)["job_id"])
        self.assertEqual(job["status"], "complete", job["error"])
        result = job["result"]
        self.assertEqual(result["source"], "engine")
        self.assertEqual(result["snapshot"]["analysis"]["before"]["visits"], 123)
        self.assertEqual(result["base_snapshot"]["analysis"]["status"], "complete")
        self.assertEqual(result["snapshot"]["analysis"]["recommendation"]["move"], "J10")
        self.assertEqual(self.engine.node.root.get_property("PB"), "黑方")
        self.assertEqual(self.current_root.children[0].move.gtp(), "D6")
        self.assertEqual(self.current_root.children[0].analysis["root"], None)
        archive = database.get_game_archive(self.record_id)
        root_snapshot = next(item for item in archive["review"]["snapshots"] if item["depth"] == 0)
        self.assertEqual(root_snapshot["analysis"]["before"]["visits"], 123)
        self.assertEqual(len(database.list_players()), 2)
        self.assertTrue(all(player["total_games"] == 1 for player in database.list_players()))

    def test_engine_evaluates_variation_without_changing_saved_mainline(self):
        job = self.wait_for_job(self.manager.submit(self.record_id, 0, ["C3"])["job_id"])
        self.assertEqual(job["status"], "complete", job["error"])
        result = job["result"]
        self.assertEqual(result["snapshot"]["depth"], 1)
        self.assertEqual(result["snapshot"]["position"]["last_move"]["gtp"], "C3")
        self.assertEqual(result["base_snapshot"]["depth"], 0)
        self.assertEqual(result["variation"]["moves"], ["C3"])
        self.assertEqual(result["variation"]["steps"][-1]["position"]["ownership"], result["snapshot"]["position"]["ownership"])
        archive = database.get_game_archive(self.record_id)
        saved = KaTrainSGF.parse_sgf(archive["sgf"])
        self.assertEqual(saved.children[0].move.gtp(), "A9")

    def test_missing_engine_and_illegal_move_are_reported(self):
        self.katrain.game.engines = {}
        with self.assertRaises(SnapshotError) as caught:
            self.manager.submit(self.record_id, 0)
        self.assertEqual(caught.exception.status_code, 503)
        self.katrain.game.engines = {"B": self.engine}
        with self.assertRaises(SnapshotError):
            self.manager.submit(self.record_id, 1, ["A9"])

    def test_cancel_terminates_engine_query(self):
        self.engine.blocking = True
        job = self.manager.submit(self.record_id, 0)
        deadline = time.time() + 2
        while self.engine.node is None and time.time() < deadline:
            time.sleep(0.01)
        cancelled = self.manager.cancel(job["job_id"])
        self.assertEqual(cancelled["status"], "cancelled")
        self.assertEqual(self.engine.terminated, [self.engine.node])

    def test_new_analysis_cancels_previous_query(self):
        self.engine.blocking = True
        first = self.manager.submit(self.record_id, 0)
        deadline = time.time() + 2
        while self.engine.node is None and time.time() < deadline:
            time.sleep(0.01)
        self.engine.blocking = False
        second = self.wait_for_job(self.manager.submit(self.record_id, 0)["job_id"])
        self.assertEqual(second["status"], "complete", second["error"])
        self.assertEqual(self.manager.status(first["job_id"])["status"], "cancelled")

    def test_history_query_does_not_notify_desktop(self):
        job = self.wait_for_job(self.manager.submit(self.record_id, 0)["job_id"])
        self.assertEqual(job["status"], "complete", job["error"])
        self.assertFalse(self.engine.options["notify"])

    def test_cancel_while_request_is_being_sent_terminates_it(self):
        self.katrain.game.engines = {"B": DelayedRequestEngine()}
        engine = self.katrain.game.engines["B"]
        job = self.manager.submit(self.record_id, 0)
        self.assertTrue(engine.entered.wait(2))
        cancelled = []
        cancel_thread = threading.Thread(target=lambda: cancelled.append(self.manager.cancel(job["job_id"])))
        cancel_thread.start()
        time.sleep(0.05)
        self.assertTrue(cancel_thread.is_alive())
        engine.release.set()
        cancel_thread.join(2)
        self.assertFalse(cancel_thread.is_alive())
        self.assertEqual(cancelled[0]["status"], "cancelled")
        self.assertEqual(engine.terminated, [engine.node])
        self.assertEqual(self.manager.status(job["job_id"])["status"], "cancelled")

    def test_empty_legacy_archive_keys_update_original_records(self):
        with database._conn() as db:
            db.execute("UPDATE game_records SET sgf_filename=''")
        before = database.get_game_archive_record_ids(self.record_id)
        job = self.wait_for_job(self.manager.submit(self.record_id, 0)["job_id"])
        self.assertEqual(job["status"], "complete", job["error"])
        self.assertEqual(database.get_game_archive_record_ids(self.record_id), before)
        with database._conn() as db:
            count = db.execute("SELECT COUNT(*) FROM game_records").fetchone()[0]
        self.assertEqual(count, 2)

    def test_engine_drops_cancelled_query_before_writing(self):
        from katrain.core.engine import KataGoEngine

        engine = KataGoEngine.__new__(KataGoEngine)
        node = self.current_root
        engine._terminated_nodes = WeakSet([node])
        stdin = Mock()
        engine.katago_process = SimpleNamespace(stdin=stdin)
        engine.write_queue = queue.Queue()
        engine.write_queue.put(({"moves": []}, None, None, None, node, False))
        engine.thread_lock = threading.Lock()
        engine.query_counter = 0
        engine.queries = {}
        engine.ponder_query = None
        engine.PONDER_KEY = "_kt_continuous"
        engine.katrain = SimpleNamespace(log=lambda *args, **kwargs: None)
        original_get = engine.write_queue.get
        calls = 0

        def get(*args, **kwargs):
            nonlocal calls
            calls += 1
            if calls == 1:
                return original_get(*args, **kwargs)
            engine.katago_process = None
            raise queue.Empty

        with patch.object(engine.write_queue, "get", side_effect=get):
            engine._write_stdin_thread()
        stdin.write.assert_not_called()
        self.assertEqual(engine.queries, {})

    def test_engine_cancels_active_query_with_notification_flag(self):
        from katrain.core.engine import KataGoEngine

        engine = KataGoEngine.__new__(KataGoEngine)
        engine._terminated_nodes = WeakSet()
        engine.thread_lock = threading.Lock()
        engine.queries = {"Q1": (None, None, time.time(), None, self.current_root, False)}
        engine.terminate_query = Mock()
        engine.terminate_queries(only_for_node=self.current_root)
        engine.terminate_query.assert_called_once_with("Q1")
        self.assertIn(self.current_root, engine._terminated_nodes)
        self.assertIn("Q1", engine.queries)

    def test_engine_history_callback_skips_desktop_update(self):
        from katrain.core.engine import KataGoEngine

        engine = KataGoEngine.__new__(KataGoEngine)
        payload = json.dumps({
            "id": "Q1",
            "rootInfo": {"visits": 12},
            "moveInfos": [],
        }).encode()
        stdin = Mock()
        engine.katago_process = SimpleNamespace(stdout=io.BytesIO(payload + b"\n"), stdin=stdin)
        callback = Mock()
        engine.queries = {"Q1": (callback, None, time.time(), None, self.current_root, False)}
        engine.katrain = SimpleNamespace(log=lambda *args, **kwargs: None, update_state=Mock())

        def check_alive(*args, **kwargs):
            engine.katago_process = None
            return False

        engine.check_alive = check_alive
        engine._analysis_read_thread()
        callback.assert_called_once()
        engine.katrain.update_state.assert_not_called()

    def test_new_job_rebuilds_after_previous_writeback(self):
        from katrain.gui import history_analysis

        entered = threading.Event()
        release = threading.Event()
        original_capture = history_analysis.capture_game
        calls = 0

        def slow_capture(*args, **kwargs):
            nonlocal calls
            calls += 1
            if calls == 1:
                entered.set()
                release.wait(2)
            return original_capture(*args, **kwargs)

        with patch.object(history_analysis, "capture_game", side_effect=slow_capture):
            first = self.manager.submit(self.record_id, 0)
            self.assertTrue(entered.wait(2))
            second = []
            submit_thread = threading.Thread(target=lambda: second.append(self.manager.submit(self.record_id, 1)))
            submit_thread.start()
            time.sleep(0.05)
            self.assertTrue(submit_thread.is_alive())
            release.set()
            submit_thread.join(3)
            self.assertFalse(submit_thread.is_alive())
            self.assertEqual(self.wait_for_job(first["job_id"])["status"], "complete")
            self.assertEqual(self.wait_for_job(second[0]["job_id"])["status"], "complete")

        archive = database.get_game_archive(self.record_id)
        snapshots = {item["depth"]: item for item in archive["review"]["snapshots"]}
        self.assertEqual(snapshots[0]["analysis"]["before"]["visits"], 123)
        self.assertEqual(snapshots[1]["analysis"]["before"]["visits"], 123)

    def test_discard_cancels_analysis_and_blocks_deleted_record(self):
        self.engine.blocking = True
        job = self.manager.submit(self.record_id, 0)
        deadline = time.time() + 2
        while self.engine.node is None and time.time() < deadline:
            time.sleep(0.01)
        record_ids = database.get_game_delete_record_ids(self.record_id)
        self.manager.discard(record_ids)
        self.assertEqual(self.engine.terminated, [self.engine.node])
        with self.assertRaises(SnapshotError) as caught:
            self.manager.status(job["job_id"])
        self.assertEqual(caught.exception.status_code, 404)
        database.delete_game_records(self.record_id)
        with self.assertRaises(SnapshotError) as caught:
            self.manager.submit(self.record_id, 0)
        self.assertEqual(caught.exception.status_code, 404)

    def test_failed_delete_restores_and_restarts_active_analysis(self):
        self.engine.blocking = True
        job = self.manager.submit(self.record_id, 0)
        deadline = time.time() + 2
        while self.engine.node is None and time.time() < deadline:
            time.sleep(0.01)
        token = self.manager.discard(database.get_game_delete_record_ids(self.record_id))
        self.engine.blocking = False
        self.manager.allow_records(token)
        restored = self.wait_for_job(job["job_id"])
        self.assertEqual(restored["status"], "complete", restored["error"])
        self.assertEqual(restored["result"]["snapshot"]["analysis"]["before"]["visits"], 123)

    def test_http_analysis_lifecycle(self):
        from fastapi.testclient import TestClient
        from katrain.gui import api_server

        with patch.object(api_server, "_katrain", self.katrain), patch.object(api_server, "_history_analysis", None):
            client = TestClient(api_server.build_app())
            response = client.post(f"/api/players/games/{self.record_id}/analyze", json={"depth": 0, "moves": []})
            self.assertEqual(response.status_code, 200)
            job_id = response.json()["job_id"]
            deadline = time.time() + 5
            while time.time() < deadline:
                status = client.get(f"/api/players/games/{self.record_id}/analysis/{job_id}").json()
                if status["status"] in {"complete", "error"}:
                    break
                time.sleep(0.01)
            self.assertEqual(status["status"], "complete", status["error"])
            self.assertEqual(status["result"]["snapshot"]["analysis"]["before"]["visits"], 123)
            cancelled = client.delete(f"/api/players/games/{self.record_id}/analysis/{job_id}")
            self.assertEqual(cancelled.status_code, 200)
            self.assertEqual(cancelled.json()["status"], "complete")


if __name__ == "__main__":
    unittest.main()
