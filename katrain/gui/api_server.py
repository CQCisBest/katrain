"""KaTrain 内嵌 FastAPI — 为外部 Web 仪表盘提供分析数据。"""

import os
import re
import threading
import time

from katrain.core.game_node import GameNode


_katrain = None
_auto_saver = None
_history_analysis = None
_delete_lock = threading.Lock()
_navigation_lock = threading.Lock()
_navigation_sequence = 0


def set_katrain(katrain):
    global _katrain
    _katrain = katrain


def _focus_katrain(katrain):
    """将 KaTrain 窗口提到最前"""
    try:
        from kivy.core.window import Window
        import ctypes
        user32 = ctypes.windll.user32
        kernel32 = ctypes.windll.kernel32

        hwnd = user32.FindWindowW(None, "KaTrain")
        if not hwnd:
            hwnd = user32.FindWindowW(None, Window.title)
        if not hwnd:
            return

        # 窍门: 把当前前台线程的输入附加到自己线程，再抢焦点
        fg_hwnd = user32.GetForegroundWindow()
        fg_thread = user32.GetWindowThreadProcessId(fg_hwnd, None)
        our_thread = kernel32.GetCurrentThreadId()

        if fg_thread != our_thread:
            user32.AttachThreadInput(our_thread, fg_thread, True)

        user32.ShowWindow(hwnd, 9)  # SW_RESTORE
        user32.SetForegroundWindow(hwnd)

        if fg_thread != our_thread:
            user32.AttachThreadInput(our_thread, fg_thread, False)
    except Exception:
        pass


def _count_moves(game):
    count = 0
    node = game.root
    while node:
        if node.depth > 0:
            count += 1
        if node.children:
            node = node.ordered_children[0]
        else:
            break
    return count


def _collect_nodes(game):
    """遍历主线，收集所有有分析的节点数据"""
    nodes = []
    node = game.root
    while node:
        if node.depth > 0 and node.analysis_exists:
            wr_parent = node.parent.winrate if node.parent and node.parent.analysis_exists else None
            wr_node = node.winrate

            wr_lost = None
            if wr_parent is not None and wr_node is not None:
                sign = GameNode.player_sign(node.player)
                wr_lost = round(sign * (wr_parent - wr_node) * 100, 1)

            top_move = ""
            if node.parent and node.parent.analysis_complete:
                cands = node.parent.candidate_moves
                if cands and node.move and cands[0]["move"] != node.move.gtp():
                    top_move = cands[0]["move"]

            nodes.append({
                "depth": node.depth,
                "player": node.player,
                "gtp": node.move.gtp() if node.move else "",
                "score": node.score,
                "winrate": round(wr_node * 100, 1) if wr_node is not None else None,
                "points_lost": round(node.points_lost, 1) if node.points_lost is not None else None,
                "wr_lost": wr_lost,
                "top_move": top_move,
            })

        if node.children:
            node = node.ordered_children[0]
        else:
            break
    return nodes


def _clean_name(raw):
    """去掉 SGF 名中的 Kivy/HTML 标记 + 段位后缀 (11k)"""
    if not raw:
        return ""
    raw = re.sub(r'\[/?[^\[\]]*\]|<[^>]*>', '', raw).strip()
    # 去掉末尾的括号段位 如 HC (11k) → HC
    raw = re.sub(r'\s*\([^)]*\d+[kKdD][^)]*\)\s*$', '', raw).strip()
    return raw


def _parse_rank(text):
    """从 RankCard 显示文本中提取段位、ELO、统计数据"""
    result = {"label": "--", "elo": "", "stats": ""}
    if not text or text == "--":
        return result
    m = re.search(r'\(ELO\s*(\d+)\)', text)
    if m:
        result["elo"] = m.group(1)
    # 提取失分和首选等统计信息（ELO 之后的部分）
    m2 = re.search(r'ELO\s*\d+\)\s*(.*)', text)
    if m2:
        result["stats"] = m2.group(1).strip()
    # 查找段位标签（业余/职业/级位）
    for p in text.split("  "):
        p = p.strip()
        if p.startswith("(") or "失分" in p or "首选" in p:
            continue
        for keyword in ["业余", "职业", "级位"]:
            if keyword in p:
                result["label"] = p.split("(")[0].strip()
                return result
    result["label"] = text
    return result


def _compute_rank(game):
    katrain = _katrain
    if katrain and katrain.controls and katrain.controls.rank_card:
        katrain.controls.rank_card.update_rank(game)
        return {
            "black": _parse_rank(katrain.controls.rank_card.info_b),
            "white": _parse_rank(katrain.controls.rank_card.info_w),
        }
    return {"black": {"label": "--", "elo": ""}, "white": {"label": "--", "elo": ""}}


_GAME_ALL_CACHE = {"key": None, "time": 0.0, "data": None}
GAME_ALL_TTL_SECONDS = 2.5


def _game_all_payload(katrain):
    """meta/nodes/rank 一次返回并做短 TTL 缓存；主线或棋谱变化即失效。"""
    game = katrain and katrain.game
    if not game or not getattr(game, "root", None):
        return {
            "meta": {},
            "nodes": [],
            "rank": {"black": {"label": "--", "elo": "", "stats": ""}, "white": {"label": "--", "elo": "", "stats": ""}},
            "current_depth": 0,
            "game_id": None,
            "insert_mode": False,
            "archive_record_id": None,
        }
    total_moves = _count_moves(game)
    key = (game.game_id, total_moves)
    now = time.time()
    cache = _GAME_ALL_CACHE
    if cache["key"] == key and now - cache["time"] < GAME_ALL_TTL_SECONDS:
        heavy = cache["data"]
    else:
        heavy = {
            "meta": {
                "game_id": game.game_id,
                "black_name": _clean_name(katrain.players_info["B"].name or ""),
                "white_name": _clean_name(katrain.players_info["W"].name or ""),
                "total_moves": total_moves,
                "board_size": list(game.board_size),
            },
            "nodes": _collect_nodes(game),
            "rank": _compute_rank(game),
        }
        cache["key"] = key
        cache["time"] = now
        cache["data"] = heavy
    current = game.current_node
    return {
        **heavy,
        "current_depth": current.depth if current else 0,
        "game_id": game.game_id,
        "insert_mode": bool(game.insert_mode),
        "archive_record_id": getattr(game, "archive_record_id", None),
    }


def build_app():
    """构建 FastAPI 应用（在独立线程中调用）"""
    global _auto_saver, _history_analysis
    from fastapi import FastAPI, HTTPException
    from fastapi.middleware.cors import CORSMiddleware
    from pydantic import BaseModel, Field

    app = FastAPI(title="GoReview API")
    app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

    class NavRequest(BaseModel):
        depth: int
        game_id: str | None = None
        record_id: int | None = None
        focus: bool = False
        review: bool = True

    class ReviewSessionRequest(BaseModel):
        action: str
        game_id: str | None = None

    class HistoryAnalysisRequest(BaseModel):
        depth: int = 0
        moves: list[str] = Field(default_factory=list)
        visits: int | None = None

    @app.get("/api/game/all")
    def get_all():
        return _game_all_payload(_katrain)

    @app.get("/api/game/meta")
    def get_meta():
        katrain = _katrain
        game = katrain and katrain.game
        if not game or not game.root:
            return {}
        return {
            "game_id": game.game_id,
            "black_name": _clean_name(katrain.players_info["B"].name or ""),
            "white_name": _clean_name(katrain.players_info["W"].name or ""),
            "total_moves": _count_moves(game),
            "board_size": list(game.board_size),
        }

    @app.get("/api/game/nodes")
    def get_nodes():
        katrain = _katrain
        game = katrain and katrain.game
        if not game or not game.root:
            return []
        return _collect_nodes(game)

    @app.get("/api/game/rank")
    def get_rank():
        game = _katrain and _katrain.game
        if not game or not game.root:
            return {"black": {"label": "--", "elo": "", "stats": ""}, "white": {"label": "--", "elo": "", "stats": ""}}
        return _compute_rank(game)

    @app.get("/api/game/current")
    def get_current():
        katrain = _katrain
        game = katrain and katrain.game
        if game and game.current_node:
            return {
                "depth": game.current_node.depth,
                "game_id": game.game_id,
                "archive_record_id": getattr(game, "archive_record_id", None),
                "insert_mode": bool(game.insert_mode),
            }
        return {"depth": 0, "game_id": None, "archive_record_id": None, "insert_mode": False}

    @app.post("/api/game/review/session")
    def review_session(req: ReviewSessionRequest):
        katrain = _katrain
        game = katrain and katrain.game
        if not game or not game.root:
            return {"ok": False, "status": "no_game"}
        if req.game_id and req.game_id != game.game_id:
            return {"ok": False, "status": "game_changed"}
        if req.action == "stop":
            katrain._web_review_until = 0
            return {"ok": True, "status": "stopped"}
        if req.action not in {"start", "heartbeat"}:
            return {"ok": False, "status": "invalid_action"}
        katrain._web_review_until = time.time() + 30
        return {"ok": True, "status": "active", "expires_at": katrain._web_review_until}

    @app.get("/api/game/snapshot")
    def get_snapshot(depth: int):
        from katrain.gui.game_snapshot import SnapshotError, build_snapshot
        game = _katrain and _katrain.game
        try:
            return build_snapshot(game, depth)
        except SnapshotError as error:
            raise HTTPException(status_code=error.status_code, detail=str(error)) from error

    @app.get("/api/game/live-snapshot")
    def get_live_snapshot():
        from katrain.gui.game_snapshot import SnapshotError, build_current_snapshot
        game = _katrain and _katrain.game
        try:
            return build_current_snapshot(game)
        except SnapshotError as error:
            raise HTTPException(status_code=error.status_code, detail=str(error)) from error

    @app.get("/api/game/variation")
    def get_variation(depth: int, moves: str = ""):
        from katrain.gui.game_snapshot import SnapshotError, build_variation_snapshot
        game = _katrain and _katrain.game
        try:
            return build_variation_snapshot(game, depth, [move for move in moves.split(",") if move])
        except SnapshotError as error:
            raise HTTPException(status_code=error.status_code, detail=str(error)) from error

    @app.get("/api/game/tree")
    def get_game_tree():
        from katrain.gui.game_snapshot import SnapshotError, build_game_tree
        katrain = _katrain
        game = katrain and katrain.game
        if not game or not getattr(game, "root", None):
            raise HTTPException(status_code=404, detail="没有加载棋谱")
        return build_game_tree(game.root)

    @app.post("/api/game/navigate")
    def navigate(req: NavRequest):
        global _navigation_sequence
        from types import SimpleNamespace

        from katrain.core.game import KaTrainSGF
        from katrain.gui.database import get_game_archive, get_game_record
        from katrain.gui.game_snapshot import SnapshotError, _mainline_node

        with _navigation_lock:
            _navigation_sequence += 1
            request_id = _navigation_sequence
            katrain = _katrain
            game = katrain and katrain.game
            if not game or not game.root:
                return {"ok": False, "status": "no_game", "depth": None}
            if req.game_id and req.record_id is None and req.game_id != game.game_id:
                return {"ok": False, "status": "game_changed", "depth": game.current_node.depth}
            if game.insert_mode:
                return {"ok": False, "status": "insert_mode", "depth": game.current_node.depth}

            history = req.record_id is not None
            record = None
            move_tree = None
            navigation_game = game
            if history:
                if getattr(game, "archive_record_id", None) != req.record_id:
                    record = get_game_record(req.record_id)
                    archive = get_game_archive(req.record_id) if record else None
                    if not record or not archive or not archive["sgf"]:
                        return {"ok": False, "status": "record_not_found", "depth": game.current_node.depth}
                    try:
                        move_tree = KaTrainSGF.parse_sgf(archive["sgf"])
                    except Exception as error:
                        return {
                            "ok": False,
                            "status": "invalid_sgf",
                            "error": str(error),
                            "depth": game.current_node.depth,
                        }
                    navigation_game = SimpleNamespace(
                        root=move_tree,
                        game_id=f"archive:{req.record_id}",
                        _lock=threading.Lock(),
                    )

            try:
                _root, target, _total_moves, game_id = _mainline_node(navigation_game, req.depth)
            except SnapshotError as error:
                return {"ok": False, "status": "invalid_depth", "error": str(error), "depth": game.current_node.depth}

            if req.review:
                katrain._web_review_until = time.time() + 30

            from kivy.clock import Clock
            finished = threading.Event()
            expired = False
            result = {"ok": False, "status": "timeout", "depth": game.current_node.depth}

            def apply_navigation(_dt):
                nonlocal expired
                if expired or request_id != _navigation_sequence:
                    result.update({"ok": False, "status": "stale", "depth": None})
                    finished.set()
                    return
                if not history and katrain.game is not game:
                    result.update({"ok": False, "status": "game_changed", "depth": None})
                    finished.set()
                    return
                if history and move_tree is None and katrain.game is not game:
                    result.update({"ok": False, "status": "game_changed", "depth": None})
                    finished.set()
                    return
                try:
                    active_game = katrain.game
                    if history and move_tree is not None:
                        katrain._do_new_game(
                            move_tree=move_tree,
                            analyze_fast=True,
                            sgf_filename=record["sgf_filename"] or "",
                        )
                        active_game = katrain.game
                        active_game.archive_record_id = req.record_id
                        active_game.suppress_auto_save = True
                    if active_game.insert_mode:
                        result.update({"ok": False, "status": "insert_mode", "depth": active_game.current_node.depth})
                    else:
                        active_game.set_current_node(target)
                        result.update({
                            "ok": True,
                            "status": "navigated",
                            "depth": active_game.current_node.depth,
                            "game_id": active_game.game_id,
                            "record_id": req.record_id,
                            "history": history,
                        })
                        katrain.update_state(redraw_board=True)
                        if req.focus:
                            _focus_katrain(katrain)
                except Exception as error:
                    result.update({
                        "ok": False,
                        "status": "error",
                        "error": str(error),
                        "depth": katrain.game.current_node.depth if katrain.game else None,
                    })
                finished.set()

            Clock.schedule_once(apply_navigation, 0)
            finished.wait(2)
            if not finished.is_set():
                expired = True
                result.update({"ok": False, "status": "timeout", "depth": game.current_node.depth})
            return {
                **result,
                "game_id": result.get("game_id", game_id),
                "record_id": req.record_id,
                "history": history,
            }

    from katrain.gui.game_archive import (
        GameAutoSaver, saved_game_detail, saved_game_review, saved_game_snapshot, saved_game_variation,
    )
    from katrain.gui.history_analysis import HistoryAnalysisManager
    from katrain.gui.database import (
        init_db, list_players, get_player, get_player_trend,
        delete_game_records, get_game_delete_record_ids, get_game_record,
    )
    from fastapi.responses import PlainTextResponse
    init_db()
    if _auto_saver is None or _auto_saver.katrain is not _katrain:
        _auto_saver = GameAutoSaver(_katrain)
    if _history_analysis is None or _history_analysis.katrain is not _katrain:
        _history_analysis = HistoryAnalysisManager(_katrain)

    @app.get("/api/players/archive/status")
    def archive_status():
        return _auto_saver.status()

    @app.post("/api/players/save")
    def save_players():
        try:
            return _auto_saver.save_now()
        except Exception as error:
            return {"ok": False, "saved": [], "error": str(error)}

    @app.get("/api/players/games/{record_id}")
    def get_saved_game(record_id: int):
        detail = saved_game_detail(record_id)
        if not detail:
            raise HTTPException(status_code=404, detail="未找到该对局记录")
        return detail

    @app.delete("/api/players/games/{record_id}")
    def delete_saved_game(record_id: int):
        with _delete_lock:
            record = get_game_record(record_id)
            if not record:
                raise HTTPException(status_code=404, detail="未找到该对局记录")
            record_ids = get_game_delete_record_ids(record_id)
            analysis_token = _history_analysis.discard(record_ids)
            save_token = _auto_saver.forget_records(record_ids, record["sgf_filename"] or "")
            try:
                deleted = delete_game_records(record_id)
            except Exception:
                _history_analysis.allow_records(analysis_token)
                _auto_saver.unforget_records(save_token)
                raise
            if not deleted:
                raise HTTPException(status_code=404, detail="未找到该对局记录")
            return deleted

    @app.get("/api/players/games/{record_id}/review")
    def get_saved_review(record_id: int):
        from katrain.gui.game_snapshot import SnapshotError
        try:
            return saved_game_review(record_id)
        except SnapshotError as error:
            raise HTTPException(status_code=error.status_code, detail=str(error)) from error

    @app.get("/api/players/games/{record_id}/snapshot")
    def get_saved_snapshot(record_id: int, depth: int):
        from katrain.gui.game_snapshot import SnapshotError
        try:
            return saved_game_snapshot(record_id, depth)
        except SnapshotError as error:
            raise HTTPException(status_code=error.status_code, detail=str(error)) from error

    @app.get("/api/players/games/{record_id}/variation")
    def get_saved_variation(record_id: int, depth: int, moves: str = ""):
        from katrain.gui.game_snapshot import SnapshotError
        try:
            return saved_game_variation(record_id, depth, [move for move in moves.split(",") if move])
        except SnapshotError as error:
            raise HTTPException(status_code=error.status_code, detail=str(error)) from error

    @app.get("/api/players/games/{record_id}/tree")
    def get_saved_game_tree(record_id: int):
        from katrain.gui.game_archive import get_game_archive
        from katrain.gui.game_snapshot import SnapshotError, build_sgf_game_tree
        archive = get_game_archive(record_id)
        if not archive or not archive["sgf"]:
            raise HTTPException(status_code=404, detail="该对局记录没有保存棋谱")
        try:
            return build_sgf_game_tree(archive["sgf"])
        except SnapshotError as error:
            raise HTTPException(status_code=error.status_code, detail=str(error)) from error

    @app.post("/api/players/games/{record_id}/analyze")
    def analyze_saved_game(record_id: int, req: HistoryAnalysisRequest):
        from katrain.gui.game_snapshot import SnapshotError
        try:
            return _history_analysis.submit(record_id, req.depth, req.moves, req.visits)
        except SnapshotError as error:
            raise HTTPException(status_code=error.status_code, detail=str(error)) from error

    @app.get("/api/players/games/{record_id}/analysis/{job_id}")
    def get_saved_analysis(record_id: int, job_id: str):
        from katrain.gui.game_snapshot import SnapshotError
        try:
            return _history_analysis.status(job_id)
        except SnapshotError as error:
            raise HTTPException(status_code=error.status_code, detail=str(error)) from error

    @app.delete("/api/players/games/{record_id}/analysis/{job_id}")
    def cancel_saved_analysis(record_id: int, job_id: str):
        from katrain.gui.game_snapshot import SnapshotError
        try:
            return _history_analysis.cancel(job_id)
        except SnapshotError as error:
            raise HTTPException(status_code=error.status_code, detail=str(error)) from error

    @app.get("/api/players/games/{record_id}/sgf", response_class=PlainTextResponse)
    def get_saved_sgf(record_id: int):
        from katrain.gui.game_archive import get_game_archive
        archive = get_game_archive(record_id)
        if not archive or not archive["sgf"]:
            raise HTTPException(status_code=404, detail="该对局记录没有保存棋谱")
        return PlainTextResponse(
            archive["sgf"],
            headers={"Content-Disposition": f'attachment; filename="game-{record_id}.sgf"'},
        )

    @app.get("/api/players")
    def get_players():
        return list_players()

    @app.get("/api/players/{player_id}")
    def get_player_detail(player_id: int):
        return get_player(player_id)

    @app.get("/api/players/{player_id}/trend")
    def get_player_trend_endpoint(player_id: int):
        return get_player_trend(player_id)

    return app


def start_archive(katrain):
    from katrain.gui.game_archive import GameAutoSaver
    global _auto_saver
    if _auto_saver is None or _auto_saver.katrain is not katrain:
        if _auto_saver is not None:
            _auto_saver.stop()
        _auto_saver = GameAutoSaver(katrain)
    _auto_saver.start()


def run_server(katrain, host="0.0.0.0", port=8765):
    import uvicorn

    set_katrain(katrain)
    app = build_app()

    dist_path = os.path.join(os.path.dirname(__file__), "..", "..", "web", "dist")
    if os.path.exists(dist_path):
        from fastapi.staticfiles import StaticFiles
        app.mount("/", StaticFiles(directory=dist_path, html=True), name="static")

    uvicorn.run(app, host=host, port=port, log_level="warning")


def start_server(katrain):
    t = threading.Thread(target=run_server, args=(katrain,), daemon=True)
    t.start()
