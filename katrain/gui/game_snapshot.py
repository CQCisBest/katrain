import math
import threading

from katrain.core.game import BaseGame, KaTrainSGF, IllegalMoveException
from katrain.core.sgf_parser import Move


class SnapshotError(Exception):
    def __init__(self, message, status_code=422):
        super().__init__(message)
        self.status_code = status_code


def _mainline_node(game, depth):
    if game is None or not getattr(game, "root", None):
        raise SnapshotError("没有加载棋谱", 404)
    if depth < 0:
        raise SnapshotError("手数不能小于 0")

    with game._lock:
        root = game.root
        game_id = game.game_id
        node = root
        total_moves = 0
        while node.children:
            node = node.ordered_children[0]
            total_moves = max(total_moves, node.depth)
        if depth > total_moves:
            raise SnapshotError(f"手数超出范围，最大为 {total_moves}")

        node = root
        while node.depth < depth:
            if not node.children:
                raise SnapshotError("主线深度不连续")
            node = node.ordered_children[0]
        return root, node, total_moves, game_id


def _replay(game, root, target):
    replay = BaseGame.__new__(BaseGame)
    replay.katrain = game.katrain
    replay._lock = threading.Lock()
    replay.root = root
    replay.current_node = root
    replay.insert_mode = False
    replay._calculate_groups()
    replay.set_current_node(target)
    return replay


def _mover_winrate(winrate_pct, player):
    if winrate_pct is None:
        return None
    return round(winrate_pct if player == "B" else 100 - winrate_pct, 1)


def _root_snapshot(node, player):
    try:
        root = (node.analysis or {}).get("root")
    except Exception:
        return None
    if not isinstance(root, dict):
        return None
    winrate = root.get("winrate")
    winrate_pct = round(winrate * 100, 1) if isinstance(winrate, (int, float)) else None
    return {
        "score_lead": root.get("scoreLead"),
        "winrate_pct": winrate_pct,
        "winrate_pct_for_mover": _mover_winrate(winrate_pct, player),
        "player": player,
        "visits": root.get("visits", 0),
    }


def _candidate_snapshot(candidate, player):
    winrate = candidate.get("winrate")
    winrate_pct = round(winrate * 100, 1) if isinstance(winrate, (int, float)) else None
    move = Move.from_gtp(str(candidate.get("move", "")))
    score_lead = candidate.get("scoreLead")
    sign = 1 if player == "B" else -1
    winrate_lost = candidate.get("winrateLost")
    return {
        "move": move.gtp(),
        "x": move.coords[0] if move.coords else None,
        "y": move.coords[1] if move.coords else None,
        "player": player,
        "order": candidate.get("order", 999),
        "visits": candidate.get("visits", 0),
        "score_lead": score_lead,
        "score_lead_for_mover": round(sign * score_lead, 1) if isinstance(score_lead, (int, float)) else None,
        "winrate_pct": winrate_pct,
        "winrate_pct_for_mover": _mover_winrate(winrate_pct, player),
        "points_lost": candidate.get("pointsLost"),
        "relative_points_lost": candidate.get("relativePointsLost"),
        "winrate_lost_pct": round(winrate_lost * 100, 1) if isinstance(winrate_lost, (int, float)) else None,
        "pv": list(candidate.get("pv") or []),
    }


def _move_snapshot(node):
    move = node.move
    if move is None:
        return None
    return {
        "x": move.coords[0] if move.coords else None,
        "y": move.coords[1] if move.coords else None,
        "gtp": move.gtp(),
        "player": move.player,
    }


def _ownership_snapshot(node, size_x, size_y):
    for source in (node, node.parent):
        if source is None:
            continue
        try:
            ownership = source.ownership
        except Exception:
            continue
        squares = size_x * size_y
        if not isinstance(ownership, (list, tuple)) or len(ownership) < squares:
            continue
        values = [
            round(float(value), 3) if isinstance(value, (int, float)) and math.isfinite(value) else 0.0
            for value in ownership[:squares]
        ]
        return values, source is node
    return None, False


def _position_snapshot(replay, node):
    size_x, size_y = replay.board_size
    ownership, ownership_exact = _ownership_snapshot(node, size_x, size_y)
    board = []
    for y in range(size_y - 1, -1, -1):
        row = []
        for x in range(size_x):
            chain_id = replay.board[y][x]
            row.append(None if chain_id < 0 else replay.chains[chain_id][0].player)
        board.append(row)
    last_capture = [
        {"x": move.coords[0], "y": move.coords[1], "player": move.player}
        for move in replay.last_capture
        if move.coords is not None
    ]
    return {
        "board": board,
        "to_move": node.next_player,
        "last_move": _move_snapshot(node),
        "last_capture": last_capture,
        "captured": dict(replay.prisoner_count),
        "ownership": ownership,
        "ownership_exact": ownership_exact,
    }


def _move_winrate(node):
    try:
        root = (node.analysis or {}).get("root")
        winrate = root.get("winrate") if isinstance(root, dict) else None
    except Exception:
        winrate = None
    return round(winrate * 100, 1) if isinstance(winrate, (int, float)) else None


def _actual_move_snapshot(node):
    if node.parent is None:
        return None
    try:
        points_lost = node.points_lost
    except Exception:
        points_lost = None
    try:
        parent_winrate = node.parent.winrate
        node_winrate = node.winrate
        sign = node.player_sign(node.player)
        winrate_lost = round(sign * (parent_winrate - node_winrate) * 100, 1) if (
            parent_winrate is not None and node_winrate is not None
        ) else None
    except Exception:
        winrate_lost = None
    move = _move_snapshot(node)
    if move is None:
        return None
    winrate_pct = _move_winrate(node)
    return {
        **move,
        "winrate_pct": winrate_pct,
        "winrate_pct_for_mover": _mover_winrate(winrate_pct, node.player),
        "points_lost": round(points_lost, 1) if points_lost is not None else None,
        "winrate_lost_pct": winrate_lost,
    }


def _next_move_snapshot(node, candidates):
    if not node.children:
        return None
    child = node.ordered_children[0]
    move = _move_snapshot(child)
    if move is None:
        return None
    try:
        points_lost = child.points_lost
    except Exception:
        points_lost = None
    try:
        parent_winrate = node.winrate
        child_winrate = child.winrate
        sign = child.player_sign(child.player)
        winrate_lost = round(sign * (parent_winrate - child_winrate) * 100, 1) if (
            parent_winrate is not None and child_winrate is not None
        ) else None
    except Exception:
        winrate_lost = None
    candidate = next((item for item in candidates if item["move"] == move["gtp"]), None)
    winrate_pct = _move_winrate(child)
    if winrate_pct is None and candidate:
        winrate_pct = candidate["winrate_pct"]
    return {
        **move,
        "winrate_pct": winrate_pct,
        "winrate_pct_for_mover": _mover_winrate(winrate_pct, child.player),
        "points_lost": round(points_lost, 1) if points_lost is not None else None,
        "winrate_lost_pct": winrate_lost,
    }


def _policy_snapshot(node, limit=12):
    try:
        ranking = node.policy_ranking or []
    except Exception:
        ranking = []
    points = []
    for probability, move in ranking[:limit]:
        points.append({
            "move": move.gtp(),
            "x": move.coords[0] if move.coords else None,
            "y": move.coords[1] if move.coords else None,
            "probability": round(probability, 4),
        })
    return {"available": bool(points), "points": points}


def _snapshot_from_replay(replay, target, total_moves, game_id):
    position = _position_snapshot(replay, target)
    size_x, size_y = replay.board_size

    next_node = target.ordered_children[0] if target.children else None
    candidates = []
    try:
        candidates = [_candidate_snapshot(candidate, target.next_player) for candidate in target.candidate_moves[:12]]
    except Exception:
        candidates = []
    before = _root_snapshot(target, target.next_player)
    after = _root_snapshot(next_node, next_node.player) if next_node is not None else None
    policy = _policy_snapshot(target)

    try:
        completed = bool(target.analysis_complete)
    except Exception:
        completed = False
    if before is None and after is None and not candidates:
        status = "unavailable"
    else:
        status = "complete" if completed else "partial"

    recommendation = candidates[0] if candidates else None

    return {
        "game_id": game_id,
        "depth": target.depth,
        "total_moves": total_moves,
        "board_size": [size_x, size_y],
        "position": position,
        "move": _actual_move_snapshot(target),
        "next_move": _next_move_snapshot(target, candidates),
        "analysis": {
            "context_depth": target.depth,
            "completed": completed,
            "status": status,
            "before": before,
            "after": after,
            "recommendation": recommendation,
            "candidates": candidates,
            "policy": policy,
        },
    }


def build_snapshot(game, depth):
    root, target, total_moves, game_id = _mainline_node(game, depth)
    try:
        replay = _replay(game, root, target)
    except SnapshotError:
        raise
    except Exception as error:
        raise SnapshotError(f"无法重放局面：{error}") from error

    if getattr(game, "root", None) is not root or getattr(game, "game_id", None) != game_id:
        raise SnapshotError("棋谱已切换，请重试", 409)
    return _snapshot_from_replay(replay, target, total_moves, game_id)


MAX_TREE_NODES = 3000


def build_game_tree(root_node):
    """把棋谱树递归序列化为网页着法树数据；实时局 GameNode 与存档 SGFNode 共用。"""
    counter = [0]
    truncated = [False]

    def is_game_node(node):
        return hasattr(node, "ordered_children")

    def winrate_percent(node):
        if not is_game_node(node):
            return None
        try:
            value = node.winrate
        except Exception:
            value = None
        return round(value * 100, 1) if value is not None else None

    def visits_of(node):
        if not is_game_node(node):
            return None
        try:
            return node.root_visits or None
        except Exception:
            return None

    def walk(node, mainline):
        if counter[0] >= MAX_TREE_NODES:
            truncated[0] = True
            return None
        counter[0] += 1
        move = node.move
        gtp = None
        player = None
        number = None
        if move is not None:
            try:
                gtp = move.gtp()
            except Exception:
                gtp = None
            player = getattr(move, "player", None)
            number = getattr(node, "depth", None)
        children = []
        ordered = node.ordered_children if is_game_node(node) else node.children
        for index, child in enumerate(ordered):
            child_gtp = None
            if child.move is not None:
                try:
                    child_gtp = child.move.gtp()
                except Exception:
                    child_gtp = None
            if child_gtp == "pass":
                continue
            sub = walk(child, mainline and index == 0)
            if sub is not None:
                children.append(sub)
        return {
            "number": number,
            "gtp": gtp,
            "player": player,
            "winrate": winrate_percent(node),
            "visits": visits_of(node),
            "mainline": mainline,
            "children": children,
        }

    tree = walk(root_node, True) or {"number": None, "gtp": None, "player": None, "winrate": None, "visits": None, "mainline": True, "children": []}
    tree["truncated"] = truncated[0]
    return tree


def build_sgf_game_tree(sgf_text):
    from katrain.core.sgf_parser import ParseError, SGF

    try:
        root = SGF.parse_sgf(sgf_text)
    except ParseError as error:
        raise SnapshotError(f"棋谱解析失败：{error}", 422) from error
    return build_game_tree(root)


def build_current_snapshot(game):
    if game is None or not getattr(game, "root", None) or not getattr(game, "current_node", None):
        raise SnapshotError("没有加载棋谱", 404)
    with game._lock:
        root = game.root
        target = game.current_node
        game_id = game.game_id
        total_moves = target.depth
        node = root
        while node.children:
            node = node.ordered_children[0]
            total_moves = max(total_moves, node.depth)
        try:
            replay = _replay(game, root, target)
        except SnapshotError:
            raise
        except Exception as error:
            raise SnapshotError(f"无法重放当前局面：{error}") from error
        if getattr(game, "root", None) is not root or getattr(game, "game_id", None) != game_id:
            raise SnapshotError("棋谱已切换，请重试", 409)
        if getattr(game, "current_node", None) is not target:
            raise SnapshotError("当前局面已变化，请重试", 409)
        snapshot = _snapshot_from_replay(replay, target, total_moves, game_id)
    snapshot["archive_record_id"] = getattr(game, "archive_record_id", None)
    snapshot["live"] = True
    return snapshot


def build_review_archive(game):
    if game is None or not getattr(game, "root", None):
        raise SnapshotError("没有加载棋谱", 404)
    with game._lock:
        root = game.root
        game_id = game.game_id
        mainline = []
        node = root
        while node:
            mainline.append(node)
            node = node.ordered_children[0] if node.children else None
        replay = BaseGame.__new__(BaseGame)
        replay.katrain = game.katrain
        replay._lock = threading.Lock()
        replay.root = root
        replay.current_node = root
        replay.insert_mode = False
        replay._calculate_groups()
        snapshots = []
        for node in mainline:
            if node is not root:
                replay.current_node = node
                if node.clear_placements:
                    replay._calculate_groups()
                else:
                    for move in node.move_with_placements:
                        replay._validate_move_and_update_chains(move, True)
            snapshots.append(_snapshot_from_replay(replay, node, mainline[-1].depth, game_id))
        if getattr(game, "root", None) is not root or getattr(game, "game_id", None) != game_id:
            raise SnapshotError("棋谱已切换，请重试", 409)
    return {
        "version": 1,
        "game_id": game_id,
        "board_size": snapshots[0]["board_size"],
        "total_moves": mainline[-1].depth,
        "snapshots": snapshots,
    }


def build_variation_snapshot(game, depth, moves):
    if len(moves) > 20:
        raise SnapshotError("试下变化最多支持 20 手")
    root, _target, _total_moves, game_id = _mainline_node(game, depth)
    try:
        variation_root = KaTrainSGF.parse_sgf(root.sgf())
        target = variation_root
        while target.depth < depth:
            if not target.children:
                raise SnapshotError("主线深度不连续")
            target = target.ordered_children[0]
        replay = _replay(game, variation_root, target)
    except SnapshotError:
        raise
    except Exception as error:
        raise SnapshotError(f"无法创建试下局面：{error}") from error

    steps = []
    canonical_moves = []
    for raw_move in moves:
        move_text = str(raw_move).strip()
        if not move_text:
            continue
        try:
            move = Move.from_gtp(move_text, replay.current_node.next_player)
        except Exception as error:
            raise SnapshotError(f"无效着法：{move_text}") from error
        try:
            played = replay.play(move)
        except IllegalMoveException as error:
            raise SnapshotError(f"着法不合法：{move_text}（{error}）") from error
        canonical_moves.append(move.gtp())
        steps.append({
            "move": _move_snapshot(played),
            "position": _position_snapshot(replay, played),
        })

    if getattr(game, "root", None) is not root or getattr(game, "game_id", None) != game_id:
        raise SnapshotError("棋谱已切换，请重试", 409)
    return {
        "game_id": game_id,
        "depth": depth,
        "moves": canonical_moves,
        "base_position": _position_snapshot(replay, target) if not steps else None,
        "steps": steps,
    }
