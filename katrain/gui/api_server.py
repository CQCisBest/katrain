"""KaTrain 内嵌 FastAPI — 为外部 Web 仪表盘提供分析数据。"""

import os
import re
import threading

from katrain.core.game_node import GameNode


_katrain = None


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


def build_app():
    """构建 FastAPI 应用（在独立线程中调用）"""
    from fastapi import FastAPI
    from fastapi.middleware.cors import CORSMiddleware
    from pydantic import BaseModel

    app = FastAPI(title="GoReview API")
    app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

    class NavRequest(BaseModel):
        depth: int

    @app.get("/api/game/meta")
    def get_meta():
        katrain = _katrain
        game = katrain and katrain.game
        if not game or not game.root:
            return {}
        return {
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
            return {"depth": game.current_node.depth}
        return {"depth": 0}

    @app.post("/api/game/navigate")
    def navigate(req: NavRequest):
        katrain = _katrain
        game = katrain and katrain.game
        if not game or not game.root:
            return {"ok": False}

        node = game.root
        while node and node.depth < req.depth:
            if node.children:
                node = node.children[0]
            else:
                break

        if node and node.depth == req.depth:
            from kivy.clock import Clock
            target = node
            Clock.schedule_once(lambda _dt: game.set_current_node(target), 0)
            Clock.schedule_once(lambda _dt: katrain.update_state(), 0.05)
            Clock.schedule_once(lambda _dt: _focus_katrain(katrain), 0.1)
            return {"ok": True}

        return {"ok": False}

    # ── 棋手数据库 ──
    from katrain.gui.database import (
        init_db, upsert_player, save_game_record,
        list_players, get_player, get_player_trend,
        get_game_result, get_game_date,
    )
    from pydantic import BaseModel as BM
    init_db()

    class SaveRequest(BM):
        pass

    @app.post("/api/players/save")
    def save_players():
        katrain = _katrain
        game = katrain and katrain.game
        if not game or not game.root:
            return {"ok": False, "error": "没有加载棋谱"}
        rank = _compute_rank(game)
        date = get_game_date(game)
        result = get_game_result(game)

        # 从 rank text 中提取 stats
        def extract_stats(player):
            info = rank[player]
            text = f"{info.get('label','')} {info.get('stats','')} (ELO {info.get('elo','')})"
            m = re.search(r'失分:(\d+\.?\d*)', text)
            avg_loss = float(m.group(1)) if m else 0
            m2 = re.search(r'首选:(\d+\.?\d*)', text)
            top1 = float(m2.group(1)) if m2 else 0
            m3 = re.search(r'(\d+)手', text)
            moves = int(m3.group(1)) if m3 else 0
            return int(info.get("elo") or 0), info.get("label", ""), avg_loss, top1, moves

        sgf_name = ""
        try:
            from katrain.core.game import KaTrainSGF
            sgf_name = getattr(game, "_sgf_path", "") or ""
        except Exception:
            pass

        saved = []
        for bw, player_key in [("B", "black"), ("W", "white")]:
            name = katrain.players_info[bw].name or "未命名"
            name = re.sub(r'\[/?[^\[\]]*\]|<[^>]*>', '', name).strip()
            name = re.sub(r'\s*\([^)]*\d+[kKdD][^)]*\)\s*$', '', name).strip()
            if not name:
                continue
            opp = katrain.players_info["W" if bw == "B" else "B"].name or "对手"
            opp = re.sub(r'\[/?[^\[\]]*\]|<[^>]*>', '', opp).strip()
            opp = re.sub(r'\s*\([^)]*\d+[kKdD][^)]*\)\s*$', '', opp).strip()
            elo, label, avg_loss, top1, moves = extract_stats(player_key)
            pid = upsert_player(name)
            if pid:
                save_game_record(
                    player_id=pid, opponent_name=opp, color=bw, game_date=date,
                    estimated_elo=elo, rank_label=label,
                    avg_points_lost=avg_loss, top1_match_rate=top1,
                    analyzed_moves=moves, game_result=result,
                    sgf_filename=sgf_name,
                )
                saved.append(name)
        return {"ok": True, "saved": saved}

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
