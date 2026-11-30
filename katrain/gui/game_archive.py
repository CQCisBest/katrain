import json
import os
import threading
import weakref
from datetime import datetime
from types import SimpleNamespace

from katrain.core.constants import SGF_INTERNAL_COMMENTS_MARKER
from katrain.core.game import KaTrainSGF
from katrain.gui.database import (
    get_game_archive,
    get_game_archive_record_ids,
    get_game_final_position,
    get_game_record,
    save_game_record,
    upsert_player,
)
from katrain.gui.game_snapshot import SnapshotError, build_snapshot, build_review_archive, build_variation_snapshot
from katrain.gui.rank_card import analyze_rank


def clean_player_name(value):
    import re
    if not value or SGF_INTERNAL_COMMENTS_MARKER in str(value):
        return ""
    name = re.sub(r"\[/?[^\[\]]*\]|<[^>]*>", "", str(value)).strip()
    return re.sub(r"\s*\([^)]*\d+[kKdD][^)]*\)\s*$", "", name).strip()


def _mainline(game):
    with game._lock:
        nodes = []
        node = game.root
        while node:
            nodes.append(node)
            node = node.ordered_children[0] if node.children else None
        return nodes


def _signature(game, nodes):
    values = [
        id(game), len(nodes),
        game.root.get_property("PB", ""), game.root.get_property("PW", ""),
        game.root.get_property("RE", ""), game.root.get_property("DT", ""),
    ]
    for node in nodes:
        analysis = node.analysis or {}
        root_info = analysis.get("root") or {}
        candidates = node.candidate_moves
        values.extend((
            node.depth,
            node.move.gtp() if node.move else "",
            node.end_state,
            bool(node.analysis_exists),
            root_info.get("visits", 0),
            root_info.get("winrate"),
            len(candidates),
            candidates[0].get("move") if candidates else "",
            getattr(node, "points_lost", None),
        ))
    return tuple(values)


def _names(game):
    names = {}
    for player in ("B", "W"):
        value = game.root.get_property("P" + player, "")
        if not value:
            value = getattr(game.katrain.players_info[player], "name", "") if game.katrain else ""
        names[player] = clean_player_name(value)
    return names


def _result(game, nodes):
    if nodes:
        final = nodes[-1]
        if final.end_state:
            return str(final.end_state)
        if final.parent and final.is_pass and final.parent.is_pass:
            return str(game.root.get_property("RE", "") or "终局")
    return str(game.root.get_property("RE", "") or "")


def _game_archive_key(game):
    filename = getattr(game, "sgf_filename", "") or ""
    return getattr(game, "archive_key", "") or (
        os.path.abspath(filename) if filename else f"memory:{game.game_id}"
    )


def capture_game(game, archive_record_ids=None):
    if game is None or not getattr(game, "root", None):
        return {"ok": False, "error": "没有加载棋谱", "saved": []}
    nodes = _mainline(game)
    if len(nodes) <= 1:
        return {"ok": False, "error": "棋谱还没有落子", "saved": []}
    names = _names(game)
    if not any(names.values()):
        return {"ok": False, "error": "当前棋谱没有可保存的棋手姓名", "saved": []}

    signature = _signature(game, nodes)
    archive = build_review_archive(game)
    stats = analyze_rank(game)
    try:
        sgf_data = game.root.sgf(save_analysis=True)
    except Exception:
        sgf_data = game.root.sgf()
    result = _result(game, nodes)
    game_date = str(game.root.get_property("DT", "") or "")
    filename = getattr(game, "sgf_filename", "") or ""
    if not game_date:
        try:
            game_date = datetime.fromtimestamp(os.path.getmtime(filename)).strftime("%Y-%m-%d")
        except (OSError, TypeError, ValueError):
            game_date = datetime.now().strftime("%Y-%m-%d")
    sgf_name = _game_archive_key(game)
    review_data = json.dumps(archive, ensure_ascii=False, separators=(",", ":"))
    record_ids = []
    saved = []
    for player in ("B", "W"):
        if not names[player]:
            continue
        opponent = names["W" if player == "B" else "B"]
        player_stats = stats[player]
        player_id = upsert_player(names[player])
        if not player_id:
            continue
        record_id = save_game_record(
            player_id=player_id,
            opponent_name=opponent,
            color=player,
            game_date=game_date,
            estimated_elo=player_stats["elo"] or None,
            rank_label=player_stats["label"],
            avg_points_lost=player_stats["avg_points_lost"],
            top1_match_rate=player_stats["top1_match_rate"],
            analyzed_moves=player_stats["analyzed_moves"],
            game_result=result,
            sgf_filename=sgf_name,
            sgf_data=sgf_data,
            review_data=review_data,
            black_name=names["B"],
            white_name=names["W"],
            total_moves=nodes[-1].depth,
            board_size=json.dumps(archive["board_size"]),
            record_id=(archive_record_ids or {}).get(player),
        )
        saved.append(names[player])
        record_ids.append(record_id)
    return {
        "ok": bool(saved),
        "saved": saved,
        "record_ids": record_ids,
        "total_moves": nodes[-1].depth,
        "analyzed_moves": sum(item["analyzed_moves"] for item in stats.values()),
        "signature": signature,
    }


def _saved_sgf_game(archive, record_id):
    root = KaTrainSGF.parse_sgf(archive["sgf"])
    return SimpleNamespace(root=root, game_id=f"archive:{record_id}", _lock=threading.Lock(), katrain=None)


def _sgf_total_moves(root):
    node = root
    while node.children:
        node = node.ordered_children[0]
    return node.depth


def _merge_saved_position(saved_position, corrected):
    saved_position = saved_position or {}
    ownership = saved_position.get("ownership")
    saved_ownership_valid = (
        isinstance(ownership, list)
        and len(ownership) == corrected["board_size"][0] * corrected["board_size"][1]
        and any(ownership)
    )
    return {
        **corrected["position"],
        "ownership": ownership if saved_ownership_valid else corrected["position"]["ownership"],
        "ownership_exact": saved_position.get("ownership_exact", True) if saved_ownership_valid else corrected["position"]["ownership_exact"],
    }


def saved_game_detail(record_id):
    record = get_game_record(record_id)
    if not record:
        return None
    archive = get_game_archive(record_id)
    if archive and archive["sgf"]:
        game = _saved_sgf_game(archive, record_id)
        total_moves = _sgf_total_moves(game.root)
        record["total_moves"] = total_moves
        record["final_position"] = build_snapshot(game, total_moves)["position"]
    else:
        record["final_position"] = get_game_final_position(record_id)
    for color, paired_id in get_game_archive_record_ids(record_id).items():
        paired = get_game_record(paired_id)
        if paired:
            prefix = "black" if color == "B" else "white"
            record[f"{prefix}_rank_label"] = paired["rank_label"]
            record[f"{prefix}_estimated_elo"] = paired["estimated_elo"]
    return record


def saved_game_review(record_id):
    archive = get_game_archive(record_id)
    if not archive or not archive["review"]:
        raise SnapshotError("该历史记录没有复盘数据，请重新打开棋谱并等待自动保存", 404)
    review = archive["review"]
    if not archive["sgf"]:
        return review
    game = _saved_sgf_game(archive, record_id)
    total_moves = _sgf_total_moves(game.root)
    snapshots = []
    for saved in review["snapshots"]:
        depth = saved["depth"]
        if depth > total_moves:
            raise SnapshotError(f"手数超出范围，最大为 {total_moves}")
        corrected = build_snapshot(game, depth)
        snapshots.append({
            **saved,
            "depth": corrected["depth"],
            "total_moves": corrected["total_moves"],
            "board_size": corrected["board_size"],
            "position": _merge_saved_position(saved.get("position"), corrected),
        })
    return {
        **review,
        "board_size": snapshots[0]["board_size"] if snapshots else review.get("board_size"),
        "total_moves": total_moves,
        "snapshots": snapshots,
    }


def saved_game_snapshot(record_id, depth):
    archive = get_game_archive(record_id)
    if not archive or not archive["review"]:
        raise SnapshotError("该历史记录没有复盘数据，请重新打开棋谱并等待自动保存", 404)
    review = archive["review"]
    if not isinstance(depth, int) or depth < 0:
        raise SnapshotError("手数不能小于 0")
    snapshots = review["snapshots"]
    snapshot = next((item for item in snapshots if item["depth"] == depth), None)
    if snapshot is None:
        raise SnapshotError(f"手数超出范围，最大为 {review['total_moves']}")
    if archive["sgf"]:
        game = _saved_sgf_game(archive, record_id)
        total_moves = _sgf_total_moves(game.root)
        if depth > total_moves:
            raise SnapshotError(f"手数超出范围，最大为 {total_moves}")
        corrected = build_snapshot(game, depth)
        return {
            **snapshot,
            "depth": corrected["depth"],
            "total_moves": corrected["total_moves"],
            "board_size": corrected["board_size"],
            "position": _merge_saved_position(snapshot.get("position"), corrected),
        }
    return snapshot


def saved_game_variation(record_id, depth, moves):
    archive = get_game_archive(record_id)
    if not archive or not archive["sgf"]:
        raise SnapshotError("该历史记录没有完整棋谱", 404)
    saved_game_snapshot(record_id, depth)
    root = KaTrainSGF.parse_sgf(archive["sgf"])
    game = SimpleNamespace(root=root, game_id=f"archive:{record_id}", _lock=threading.Lock(), katrain=None)
    return build_variation_snapshot(game, depth, moves)


class GameAutoSaver:
    def __init__(self, katrain):
        self.katrain = katrain
        self._lock = threading.Lock()
        self._save_lock = threading.Lock()
        self._busy = False
        self._event = None
        self._signatures = {}
        self._suppressed_games = []
        self._last_result = {"ok": None, "saved": [], "error": ""}
        self._last_game_id = None
        self._timer = None

    @staticmethod
    def _suppressed_game(entry):
        return entry() if isinstance(entry, weakref.ReferenceType) else entry

    def _is_suppressed_locked(self, game):
        alive = []
        suppressed = False
        for entry in self._suppressed_games:
            current = self._suppressed_game(entry)
            if current is None:
                continue
            alive.append(entry)
            suppressed = suppressed or current is game
        self._suppressed_games = alive
        return suppressed

    def _suppress_locked(self, game):
        if not self._is_suppressed_locked(game):
            try:
                self._suppressed_games.append(weakref.ref(game))
            except TypeError:
                self._suppressed_games.append(game)

    def _unsuppress_locked(self, game):
        self._suppressed_games = [
            entry for entry in self._suppressed_games if self._suppressed_game(entry) is not game
        ]

    def start(self):
        if self._timer is not None:
            return
        from kivy.clock import Clock
        self._timer = Clock.schedule_interval(self._tick, 2)
        Clock.schedule_once(self._tick, 0.5)

    def stop(self):
        if self._timer is not None:
            self._timer.cancel()
            self._timer = None

    def _tick(self, _dt=0):
        if self._busy:
            return
        game = getattr(self.katrain, "game", None)
        if game is None or not getattr(game, "root", None):
            return
        if getattr(game, "suppress_auto_save", False):
            return
        nodes = _mainline(game)
        signature = _signature(game, nodes)
        with self._lock:
            if self._is_suppressed_locked(game):
                return
            if self._signatures.get(id(game)) == signature:
                return
            self._busy = True
        threading.Thread(target=self._persist, args=(game, signature), daemon=True).start()

    def _persist(self, game, signature):
        try:
            with self._save_lock:
                with self._lock:
                    if self._is_suppressed_locked(game):
                        self._last_result = {"ok": False, "saved": [], "error": "该对局已从历史记录删除"}
                        self._last_game_id = id(game)
                        return
                result = capture_game(game)
                with self._lock:
                    if result.get("ok"):
                        self._signatures[id(game)] = result.pop("signature")
                    self._last_result = {key: value for key, value in result.items() if key != "signature"}
                    self._last_game_id = id(game)
        except Exception as error:
            with self._lock:
                self._last_result = {"ok": False, "saved": [], "error": str(error)}
                self._last_game_id = id(game)
        finally:
            with self._lock:
                self._busy = False

    def save_now(self):
        game = getattr(self.katrain, "game", None)
        if game is None:
            return {"ok": False, "saved": [], "error": "没有加载棋谱"}
        nodes = _mainline(game)
        signature = _signature(game, nodes)
        with self._save_lock:
            with self._lock:
                if self._is_suppressed_locked(game):
                    return {"ok": False, "saved": [], "error": "该对局已从历史记录删除"}
                if self._signatures.get(id(game)) == signature and self._last_result.get("ok"):
                    return dict(self._last_result)
            result = capture_game(game)
            with self._lock:
                if result.get("ok"):
                    self._signatures[id(game)] = result["signature"]
                self._last_result = {key: value for key, value in result.items() if key != "signature"}
                self._last_game_id = id(game)
            return {key: value for key, value in result.items() if key != "signature"}

    def forget_records(self, record_ids, sgf_filename=""):
        deleted_ids = set(record_ids)
        with self._save_lock:
            with self._lock:
                game = getattr(self.katrain, "game", None)
                suppressed_game = None
                if game is not None and getattr(game, "root", None):
                    current = bool(sgf_filename and _game_archive_key(game) == sgf_filename)
                    last_ids = set(self._last_result.get("record_ids", []))
                    current = current or (
                        self._last_game_id == id(game) and bool(last_ids & deleted_ids)
                    )
                    if current:
                        self._suppress_locked(game)
                        suppressed_game = game
                previous_result = dict(self._last_result)
                if deleted_ids & set(self._last_result.get("record_ids", [])):
                    self._last_result = {"ok": False, "saved": [], "error": "该对局已从历史记录删除"}
                return {"game": suppressed_game, "last_result": previous_result}

    def unforget_records(self, token):
        if not token:
            return
        with self._save_lock:
            with self._lock:
                game = token.get("game")
                if game is not None:
                    self._unsuppress_locked(game)
                self._last_result = token.get("last_result", self._last_result)

    def status(self):
        with self._lock:
            return {**self._last_result, "busy": self._busy}
