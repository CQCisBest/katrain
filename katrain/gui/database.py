"""围棋棋手数据库 — SQLite CRUD"""

import json
import os
import sqlite3
from contextlib import contextmanager

from katrain.core.constants import SGF_INTERNAL_COMMENTS_MARKER

_DB_PATH = os.path.join(os.path.dirname(__file__), "..", "..", "goreview.db")


@contextmanager
def _conn():
    connection = sqlite3.connect(_DB_PATH)
    connection.row_factory = sqlite3.Row
    try:
        with connection:
            yield connection
    finally:
        connection.close()


def init_db():
    with _conn() as db:
        db.executescript("""
            CREATE TABLE IF NOT EXISTS players (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                name        TEXT NOT NULL UNIQUE,
                total_games INTEGER DEFAULT 0,
                created_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS game_records (
                id              INTEGER PRIMARY KEY AUTOINCREMENT,
                player_id       INTEGER NOT NULL REFERENCES players(id),
                opponent_name   TEXT    NOT NULL,
                color           TEXT    NOT NULL,
                game_date       TEXT    DEFAULT '',
                estimated_elo   INTEGER DEFAULT 0,
                rank_label      TEXT    DEFAULT '',
                avg_points_lost REAL    DEFAULT 0.0,
                top1_match_rate REAL    DEFAULT 0.0,
                analyzed_moves  INTEGER DEFAULT 0,
                game_result     TEXT    DEFAULT '',
                sgf_filename    TEXT    DEFAULT '',
                sgf_data        TEXT    DEFAULT '',
                review_data     TEXT    DEFAULT '',
                black_name      TEXT    DEFAULT '',
                white_name      TEXT    DEFAULT '',
                total_moves     INTEGER DEFAULT 0,
                board_size      TEXT    DEFAULT '',
                created_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
            CREATE INDEX IF NOT EXISTS idx_records_player ON game_records(player_id);
        """)
        columns = {row["name"] for row in db.execute("PRAGMA table_info(game_records)")}
        migrations = {
            "sgf_data": "TEXT DEFAULT ''",
            "review_data": "TEXT DEFAULT ''",
            "black_name": "TEXT DEFAULT ''",
            "white_name": "TEXT DEFAULT ''",
            "total_moves": "INTEGER DEFAULT 0",
            "board_size": "TEXT DEFAULT ''",
        }
        for name, definition in migrations.items():
            if name not in columns:
                db.execute(f"ALTER TABLE game_records ADD COLUMN {name} {definition}")


def _clean_name(raw):
    """去掉 SGF 名中的 Kivy/HTML 标记 + 段位后缀 (11k)"""
    import re
    if not raw:
        return ""
    raw = re.sub(r'\[/?[^\[\]]*\]|<[^>]*>', '', raw).strip()
    raw = re.sub(r'\s*\([^)]*\d+[kKdD][^)]*\)\s*$', '', raw).strip()
    return raw


def upsert_player(name):
    """插入或获取棋手 id，同名返回已有"""
    name = _clean_name(name)
    if not name:
        return None
    with _conn() as db:
        db.execute(
            "INSERT INTO players (name) VALUES (?) ON CONFLICT(name) DO UPDATE SET name=name",
            (name,),
        )
        row = db.execute("SELECT id FROM players WHERE name=?", (name,)).fetchone()
        return row["id"] if row else None


def save_game_record(player_id, opponent_name, color, game_date,
                     estimated_elo, rank_label, avg_points_lost,
                     top1_match_rate, analyzed_moves, game_result, sgf_filename,
                     sgf_data="", review_data="", black_name="", white_name="",
                     total_moves=0, board_size="", record_id=None):
    """保存一局记录，同一棋手+同一文件→覆盖旧记录"""
    opponent_name = _clean_name(opponent_name)
    with _conn() as db:
        if record_id is None:
            existing = db.execute(
                "SELECT id FROM game_records WHERE player_id=? AND sgf_filename=?",
                (player_id, sgf_filename),
            ).fetchone()
        else:
            existing = db.execute(
                "SELECT id FROM game_records WHERE id=? AND player_id=?",
                (record_id, player_id),
            ).fetchone()
        if existing:
            db.execute(
                """UPDATE game_records SET
                    opponent_name=?, color=?, game_date=?, estimated_elo=?,
                    rank_label=?, avg_points_lost=?, top1_match_rate=?,
                    analyzed_moves=?, game_result=?, sgf_filename=?,
                    sgf_data=?, review_data=?, black_name=?, white_name=?,
                    total_moves=?, board_size=?, created_at=CURRENT_TIMESTAMP
                WHERE id=?""",
                (opponent_name, color, game_date, estimated_elo, rank_label,
                 avg_points_lost, top1_match_rate, analyzed_moves, game_result,
                 sgf_filename, sgf_data, review_data, black_name, white_name,
                 total_moves, board_size, existing["id"]),
            )
            existing_id = existing["id"]
        elif record_id is not None:
            raise ValueError(f"历史对局记录 {record_id} 已失效")
        else:
            cursor = db.execute(
                """INSERT INTO game_records
                   (player_id, opponent_name, color, game_date, estimated_elo,
                    rank_label, avg_points_lost, top1_match_rate,
                    analyzed_moves, game_result, sgf_filename, sgf_data,
                    review_data, black_name, white_name, total_moves, board_size)
                VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (player_id, opponent_name, color, game_date, estimated_elo,
                 rank_label, avg_points_lost, top1_match_rate,
                 analyzed_moves, game_result, sgf_filename, sgf_data,
                 review_data, black_name, white_name, total_moves, board_size),
            )
            existing_id = cursor.lastrowid
        db.execute(
            "UPDATE players SET total_games=(SELECT COUNT(*) FROM game_records WHERE player_id=?) WHERE id=?",
            (player_id, player_id),
        )
        return existing_id


def list_players():
    """所有棋手列表"""
    with _conn() as db:
        rows = db.execute(
            "SELECT p.*, "
            "  (SELECT estimated_elo FROM game_records WHERE player_id=p.id ORDER BY created_at DESC LIMIT 1) AS latest_elo, "
            "  (SELECT rank_label FROM game_records WHERE player_id=p.id ORDER BY created_at DESC LIMIT 1) AS latest_rank "
            "FROM players p ORDER BY total_games DESC"
        ).fetchall()
        return [dict(r) for r in rows]


def get_player(player_id):
    """棋手详情"""
    with _conn() as db:
        p = db.execute("SELECT * FROM players WHERE id=?", (player_id,)).fetchone()
        if not p:
            return None
        records = db.execute(
            "SELECT id, player_id, opponent_name, color, game_date, estimated_elo, "
            "rank_label, avg_points_lost, top1_match_rate, analyzed_moves, game_result, "
            "sgf_filename, black_name, white_name, total_moves, board_size, created_at, "
            "CASE WHEN review_data <> '' THEN 1 ELSE 0 END AS has_review "
            "FROM game_records WHERE player_id=? ORDER BY created_at DESC, id DESC",
            (player_id,),
        ).fetchall()
        return {"player": dict(p), "games": [dict(r) for r in records]}


def get_game_record(record_id):
    with _conn() as db:
        row = db.execute(
            "SELECT id, player_id, opponent_name, color, game_date, estimated_elo, "
            "rank_label, avg_points_lost, top1_match_rate, analyzed_moves, game_result, "
            "sgf_filename, black_name, white_name, total_moves, board_size, created_at, "
            "CASE WHEN review_data <> '' THEN 1 ELSE 0 END AS has_review "
            "FROM game_records WHERE id=?", (record_id,),
        ).fetchone()
        if not row:
            return None
        result = dict(row)
        result["board_size"] = json.loads(row["board_size"]) if row["board_size"] else []
        return result


def _matching_game_rows(db, source):
    columns = "id, player_id, color, opponent_name, game_date, total_moves, board_size"
    if source["sgf_filename"]:
        query = f"SELECT {columns} FROM game_records WHERE sgf_filename=?"
        params = [source["sgf_filename"]]
    elif source["sgf_data"]:
        query = f"SELECT {columns} FROM game_records WHERE sgf_filename='' AND sgf_data=?"
        params = [source["sgf_data"]]
    elif not source["black_name"] and not source["white_name"]:
        if source["review_data"]:
            return db.execute(
                f"SELECT {columns} FROM game_records WHERE sgf_filename='' AND sgf_data='' AND review_data=?",
                (source["review_data"],),
            ).fetchall()
        return db.execute(
            f"SELECT {columns} FROM game_records WHERE id=?", (source["id"],)
        ).fetchall()
    else:
        query = f"SELECT {columns} FROM game_records WHERE sgf_filename='' AND sgf_data='' AND black_name=? AND white_name=?"
        params = [source["black_name"], source["white_name"]]
        if source["game_date"]:
            query += " AND game_date=?"
            params.append(source["game_date"])
        if source["total_moves"]:
            query += " AND total_moves=?"
            params.append(source["total_moves"])
        if source["board_size"]:
            query += " AND board_size=?"
            params.append(source["board_size"])
    if (source["sgf_filename"] or source["sgf_data"]) and source["black_name"] and source["white_name"]:
        query += " AND black_name=? AND white_name=?"
        params.extend((source["black_name"], source["white_name"]))
    return db.execute(query, params).fetchall()


def get_game_delete_record_ids(record_id):
    with _conn() as db:
        source = db.execute(
            "SELECT id, player_id, color, opponent_name, sgf_filename, sgf_data, black_name, white_name, review_data, "
            "game_date, total_moves, board_size FROM game_records WHERE id=?",
            (record_id,),
        ).fetchone()
        if not source:
            return []
        rows = _matching_game_rows(db, source)
    return sorted({source["id"], *(row["id"] for row in rows)})


def get_game_archive_record_ids(record_id):
    with _conn() as db:
        source = db.execute(
            "SELECT id, player_id, color, opponent_name, sgf_filename, sgf_data, black_name, white_name, review_data, "
            "game_date, total_moves, board_size FROM game_records WHERE id=?", (record_id,)
        ).fetchone()
        if not source:
            return {}
        rows = _matching_game_rows(db, source)
    return {row["color"]: row["id"] for row in rows if row["color"] in {"B", "W"}}


def delete_game_records(record_id):
    with _conn() as db:
        source = db.execute(
            "SELECT id, player_id, color, opponent_name, sgf_filename, sgf_data, black_name, white_name, review_data, "
            "game_date, total_moves, board_size FROM game_records WHERE id=?",
            (record_id,),
        ).fetchone()
        if not source:
            return None
        rows = _matching_game_rows(db, source)
        record_ids = sorted({source["id"], *(row["id"] for row in rows)})
        player_ids = sorted({source["player_id"], *(row["player_id"] for row in rows)})
        placeholders = ",".join("?" for _ in record_ids)
        db.execute(f"DELETE FROM game_records WHERE id IN ({placeholders})", record_ids)
        for player_id in player_ids:
            db.execute(
                "UPDATE players SET total_games=(SELECT COUNT(*) FROM game_records WHERE player_id=?) WHERE id=?",
                (player_id, player_id),
            )
        players = [
            dict(row)
            for row in db.execute(
                f"SELECT id, name, total_games FROM players WHERE id IN ({','.join('?' for _ in player_ids)})",
                player_ids,
            ).fetchall()
        ]
        empty_ids = [player["id"] for player in players if player["total_games"] == 0]
        if empty_ids:
            db.execute(
                f"DELETE FROM players WHERE id IN ({','.join('?' for _ in empty_ids)})",
                empty_ids,
            )
        return {
            "record_ids": record_ids,
            "player_ids": player_ids,
            "players": [player for player in players if player["total_games"] > 0],
        }


def get_game_archive(record_id):
    with _conn() as db:
        row = db.execute(
            "SELECT sgf_data, review_data FROM game_records WHERE id=?", (record_id,),
        ).fetchone()
    if not row:
        return None
    return {
        "sgf": row["sgf_data"] or "",
        "review": json.loads(row["review_data"]) if row["review_data"] else None,
    }


def get_game_final_position(record_id):
    archive = get_game_archive(record_id)
    snapshots = archive["review"]["snapshots"] if archive and archive["review"] else []
    if not snapshots:
        return None
    final = snapshots[-1]
    position = dict(final["position"])
    if position["last_move"] is None:
        previous = next((item for item in reversed(snapshots) if item["position"]["last_move"] is not None), None)
        if previous:
            position["last_move"] = previous["position"]["last_move"]
    return position


def get_player_trend(player_id):
    """棋手 ELO 变化趋势"""
    with _conn() as db:
        rows = db.execute(
            "SELECT game_date, estimated_elo, rank_label, opponent_name, color "
            "FROM game_records WHERE player_id=? ORDER BY created_at ASC",
            (player_id,),
        ).fetchall()
        return [dict(r) for r in rows]
