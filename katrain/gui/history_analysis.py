import copy
import threading
import uuid
from types import SimpleNamespace

from katrain.core.constants import PRIORITY_ALTERNATIVES
from katrain.core.game import KaTrainSGF
from katrain.core.sgf_parser import Move
from katrain.gui.database import get_game_archive, get_game_archive_record_ids, get_game_record
from katrain.gui.game_archive import capture_game
from katrain.gui.game_snapshot import (
    SnapshotError,
    _mainline_node,
    _replay,
    _snapshot_from_replay,
    build_snapshot,
    build_variation_snapshot,
)


class HistoryAnalysisManager:
    def __init__(self, katrain):
        self.katrain = katrain
        self._lock = threading.RLock()
        self._sessions = {}
        self._jobs = {}
        self._active_job_id = None
        self._deleted_record_ids = set()

    def _session(self, record_id):
        with self._lock:
            if record_id in self._deleted_record_ids:
                raise SnapshotError("该历史对局已删除", 404)
            session = self._sessions.get(record_id)
            if session is not None:
                return session
        archive = get_game_archive(record_id)
        record = get_game_record(record_id)
        if not archive or not archive["sgf"] or not record:
            raise SnapshotError("该历史记录没有可分析的完整棋谱", 404)
        root = KaTrainSGF.parse_sgf(archive["sgf"])
        for node in root.nodes_in_tree:
            if node.analysis_from_sgf:
                node.load_analysis()
        archive_key = record["sgf_filename"] or ""
        record_ids = get_game_archive_record_ids(record_id)
        session = {
            "root": root,
            "sgf_filename": record["sgf_filename"] or "",
            "archive_key": archive_key,
            "archive_record_ids": record_ids,
        }
        with self._lock:
            if record_id in self._deleted_record_ids:
                raise SnapshotError("该历史对局已删除", 404)
            self._sessions[record_id] = session
        return session

    def _engine_for(self, node):
        game = getattr(self.katrain, "game", None)
        engines = getattr(game, "engines", {}) if game else {}
        engine = engines.get(node.next_player)
        if engine is None and engines:
            engine = next(iter(engines.values()))
        if engine is None or not hasattr(engine, "request_analysis"):
            raise SnapshotError("KaTrain 分析引擎尚未启动", 503)
        if hasattr(engine, "check_alive") and not engine.check_alive():
            raise SnapshotError("KaTrain 分析引擎当前不可用", 503)
        return engine

    def _build_game(self, record_id, depth, moves):
        session = self._session(record_id)
        with self._lock:
            root = copy.deepcopy(session["root"])
            sgf_filename = session["sgf_filename"]
            archive_key = session["archive_key"]
            archive_record_ids = dict(session["archive_record_ids"])
        game = SimpleNamespace(
            root=root,
            game_id=f"history:{record_id}",
            _lock=threading.RLock(),
            katrain=None,
            sgf_filename=sgf_filename,
            archive_key=archive_key,
            archive_record_ids=archive_record_ids,
        )
        _root, target, total_moves, _game_id = _mainline_node(game, depth)
        replay = _replay(game, root, target)
        canonical_moves = []
        for raw_move in moves:
            try:
                move = Move.from_gtp(str(raw_move), replay.current_node.next_player)
                played = replay.play(move)
            except Exception as error:
                raise SnapshotError(f"试下着法不合法：{raw_move}（{error}）") from error
            canonical_moves.append(move.gtp())
            target = played
        if any(node.clear_placements for node in target.nodes_from_root):
            raise SnapshotError("当前棋谱包含引擎不支持的棋盘清除设置", 422)
        return game, target, canonical_moves, replay, total_moves

    def submit(self, record_id, depth, moves=None, visits=None):
        if not isinstance(depth, int) or depth < 0:
            raise SnapshotError("手数不能小于 0")
        moves = list(moves or [])
        if len(moves) > 20:
            raise SnapshotError("试下变化最多支持 20 手")
        if visits is not None and (not isinstance(visits, int) or visits < 1):
            raise SnapshotError("分析访问数必须为正整数")
        session = self._session(record_id)
        game, target, canonical_moves, replay, total_moves = self._build_game(record_id, depth, moves)
        engine = self._engine_for(target)
        job_id = uuid.uuid4().hex
        job = {
            "job_id": job_id,
            "status": "queued",
            "progress": {"visits": 0, "candidates": 0},
            "result": None,
            "error": "",
            "record_id": record_id,
            "depth": depth,
            "moves": canonical_moves,
            "engine": engine,
            "node": target,
            "done": threading.Event(),
            "run_id": uuid.uuid4().hex,
            "_run_args": None,
        }
        with self._lock:
            self._cancel_active_locked()
            if self._sessions.get(record_id) is not session:
                game, target, canonical_moves, replay, total_moves = self._build_game(record_id, depth, moves)
                engine = self._engine_for(target)
                job.update(moves=canonical_moves, engine=engine, node=target)
            self._jobs[job_id] = job
            self._active_job_id = job_id
            run_args = (record_id, game, target, depth, canonical_moves, replay, total_moves, visits)
            job["_run_args"] = run_args
            response = self._public_job(job)
        threading.Thread(target=self._run, args=(*run_args, job, job["run_id"]), daemon=True).start()
        return response

    def _run(self, record_id, game, target, depth, moves, replay, total_moves, visits, job, run_id):
        done = job["done"]
        try:
            with self._lock:
                if job.get("run_id") != run_id or job["status"] == "cancelled":
                    return
                job["status"] = "running"
                target.clear_analysis()

                def receive(analysis, partial_result):
                    with self._lock:
                        if job.get("run_id") != run_id or job["status"] == "cancelled":
                            return
                        try:
                            target.set_analysis(analysis, partial_result=partial_result)
                            job["progress"] = {
                                "visits": target.root_visits,
                                "candidates": len(target.candidate_moves),
                            }
                            if not partial_result:
                                done.set()
                        except Exception as error:
                            job["error"] = f"引擎结果处理失败：{error}"
                            done.set()

                def failed(error):
                    with self._lock:
                        if job.get("run_id") == run_id and job["status"] != "cancelled":
                            job["error"] = error.get("error", str(error)) if isinstance(error, dict) else str(error)
                    done.set()

                job["engine"].request_analysis(
                    target,
                    callback=receive,
                    error_callback=failed,
                    visits=visits,
                    priority=PRIORITY_ALTERNATIVES,
                    ownership=True,
                    include_policy=True,
                    report_every=0.25,
                    notify=False,
                )
            max_time = float(self.katrain.config("engine/max_time", 10) or 10)
            if not done.wait(max(20, max_time + 15)):
                job["engine"].terminate_queries(only_for_node=target)
                raise SnapshotError("引擎分析超时，请重试")
            with self._lock:
                if job.get("run_id") != run_id or job["status"] == "cancelled" or self._active_job_id != job["job_id"]:
                    return
                if job["error"]:
                    raise SnapshotError(job["error"], 503)
            snapshot = _snapshot_from_replay(replay, target, total_moves, game.game_id)
            analyzed_variation = build_variation_snapshot(game, depth, moves)
            if analyzed_variation["steps"]:
                analyzed_variation["steps"][-1]["position"]["ownership"] = snapshot["position"]["ownership"]
            result = {
                "snapshot": snapshot,
                "base_snapshot": build_snapshot(game, depth),
                "variation": analyzed_variation,
                "source": "engine",
            }
            warning = ""
            with self._lock:
                if job.get("run_id") != run_id or job["status"] == "cancelled" or self._active_job_id != job["job_id"]:
                    return
                if not moves:
                    try:
                        saved = capture_game(game, archive_record_ids=game.archive_record_ids)
                        if not saved.get("ok"):
                            warning = saved.get("error", "分析结果未能写入历史记录")
                    except Exception as error:
                        warning = f"分析已完成，但写入历史记录失败：{error}"
                    if not warning:
                        self._sessions[record_id] = {
                            "root": copy.deepcopy(game.root),
                            "sgf_filename": game.sgf_filename,
                            "archive_key": game.archive_key,
                            "archive_record_ids": game.archive_record_ids,
                        }
                job["result"] = result
                job["warning"] = warning
                job["status"] = "complete"
        except Exception as error:
            with self._lock:
                if job.get("run_id") == run_id and job["status"] != "cancelled":
                    job["status"] = "error"
                    job["error"] = str(error)
        finally:
            done.set()
            with self._lock:
                if job.get("run_id") == run_id:
                    job.pop("_run_args", None)
                    if self._active_job_id == job["job_id"]:
                        self._active_job_id = None
                    self._prune_jobs_locked()

    def _cancel_active_locked(self):
        job_id = self._active_job_id
        if not job_id:
            return
        job = self._jobs.get(job_id)
        if job and job["status"] not in {"complete", "error", "cancelled"}:
            job["status"] = "cancelled"
            job["done"].set()
            engine = job.get("engine")
            node = job.get("node")
            if engine and node and hasattr(engine, "terminate_queries"):
                try:
                    engine.terminate_queries(only_for_node=node)
                except Exception:
                    pass
        self._active_job_id = None

    def _prune_jobs_locked(self):
        if len(self._jobs) <= 50:
            return
        finished = [job_id for job_id, job in self._jobs.items() if job["status"] in {"complete", "error", "cancelled"}]
        for job_id in finished[:len(self._jobs) - 50]:
            self._jobs.pop(job_id, None)

    def allow_records(self, token):
        if not token:
            return
        with self._lock:
            self._deleted_record_ids.difference_update(token["record_ids"])
            self._sessions.update(token["sessions"])
            restarts = []
            for job_id, (job, state, run_args) in token["jobs"].items():
                job.update(state)
                self._jobs[job_id] = job
                if run_args is not None:
                    job["status"] = "queued"
                    job["error"] = ""
                    job["done"] = threading.Event()
                    job["run_id"] = uuid.uuid4().hex
                    job["_run_args"] = run_args
                    self._active_job_id = job_id
                    restarts.append((run_args, job, job["run_id"]))
        for run_args, job, run_id in restarts:
            threading.Thread(target=self._run, args=(*run_args, job, run_id), daemon=True).start()

    def discard(self, record_ids):
        deleted_ids = set(record_ids)
        with self._lock:
            self._deleted_record_ids.update(deleted_ids)
            token = {"record_ids": deleted_ids, "sessions": {}, "jobs": {}}
            for record_id in deleted_ids:
                session = self._sessions.pop(record_id, None)
                if session is not None:
                    token["sessions"][record_id] = session
            for job_id, job in list(self._jobs.items()):
                if job.get("record_id") not in deleted_ids:
                    continue
                state = {
                    "status": job["status"],
                    "progress": dict(job["progress"]),
                    "result": job["result"],
                    "error": job["error"],
                    "warning": job.get("warning", ""),
                }
                run_args = job.get("_run_args") if job["status"] not in {"complete", "error", "cancelled"} else None
                token["jobs"][job_id] = (job, state, run_args)
                if run_args is not None:
                    job["status"] = "cancelled"
                    job["done"].set()
                    engine = job.get("engine")
                    node = job.get("node")
                    if engine and node and hasattr(engine, "terminate_queries"):
                        try:
                            engine.terminate_queries(only_for_node=node)
                        except Exception:
                            pass
                self._jobs.pop(job_id, None)
            if self._active_job_id not in self._jobs:
                self._active_job_id = None
            return token

    def cancel(self, job_id):
        with self._lock:
            job = self._jobs.get(job_id)
            if not job:
                raise SnapshotError("分析任务不存在", 404)
            if job["status"] in {"complete", "error", "cancelled"}:
                return self._public_job(job)
            job["status"] = "cancelled"
            job["done"].set()
            engine = job.get("engine")
            node = job.get("node")
            if engine and node and hasattr(engine, "terminate_queries"):
                engine.terminate_queries(only_for_node=node)
            if self._active_job_id == job_id:
                self._active_job_id = None
            return self._public_job(job)

    @staticmethod
    def _public_job(job):
        return {
            "job_id": job["job_id"],
            "status": job["status"],
            "progress": dict(job["progress"]),
            "result": job["result"],
            "error": job["error"],
            "warning": job.get("warning", ""),
        }

    def status(self, job_id):
        with self._lock:
            job = self._jobs.get(job_id)
            if not job:
                raise SnapshotError("分析任务不存在", 404)
            return self._public_job(job)
