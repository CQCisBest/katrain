"""围棋棋手数据库 — SQLite CRUD"""

import os
import sqlite3
import time
from datetime import datetime

from katrain.core.constants import SGF_INTERNAL_COMMENTS_MARKER

_DB_PATH = os.path.join(os.path.dirname(__file__), "..", "..", "goreview.db")


def _conn():
    c = sqlite3.connect(_DB_PATH)
    c.row_factory = sqlite3.Row
    return c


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
                created_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
            CREATE INDEX IF NOT EXISTS idx_records_player ON game_records(player_id);
        """)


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
                     top1_match_rate, analyzed_moves, game_result, sgf_filename):
    """保存一局记录，同一棋手+同一文件→覆盖旧记录"""
    opponent_name = _clean_name(opponent_name)
    with _conn() as db:
        existing = db.execute(
            "SELECT id FROM game_records WHERE player_id=? AND sgf_filename=?",
            (player_id, sgf_filename),
        ).fetchone()
        if existing:
            db.execute(
                """UPDATE game_records SET
                    opponent_name=?, color=?, game_date=?, estimated_elo=?,
                    rank_label=?, avg_points_lost=?, top1_match_rate=?,
                    analyzed_moves=?, game_result=?, created_at=CURRENT_TIMESTAMP
                WHERE id=?""",
                (opponent_name, color, game_date, estimated_elo, rank_label,
                 avg_points_lost, top1_match_rate, analyzed_moves, game_result,
                 existing["id"]),
            )
        else:
            db.execute(
                """INSERT INTO game_records
                   (player_id, opponent_name, color, game_date, estimated_elo,
                    rank_label, avg_points_lost, top1_match_rate,
                    analyzed_moves, game_result, sgf_filename)
                VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
                (player_id, opponent_name, color, game_date, estimated_elo,
                 rank_label, avg_points_lost, top1_match_rate,
                 analyzed_moves, game_result, sgf_filename),
            )
        db.execute(
            "UPDATE players SET total_games=(SELECT COUNT(*) FROM game_records WHERE player_id=?) WHERE id=?",
            (player_id, player_id),
        )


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
            "SELECT * FROM game_records WHERE player_id=? ORDER BY created_at DESC",
            (player_id,),
        ).fetchall()
        return {"player": dict(p), "games": [dict(r) for r in records]}


def get_player_trend(player_id):
    """棋手 ELO 变化趋势"""
    with _conn() as db:
        rows = db.execute(
            "SELECT game_date, estimated_elo, rank_label, opponent_name, color "
            "FROM game_records WHERE player_id=? ORDER BY created_at ASC",
            (player_id,),
        ).fetchall()
        return [dict(r) for r in rows]


def get_game_result(game):
    """从 game 对象获取对局结果"""
    if not game or not game.end_result:
        return ""
    return str(game.end_result)


def get_game_date(game):
    """从 SGF 根节点获取对弈日期，兜底用文件修改时间"""
    if game and game.root:
        dt = game.root.get_property("DT", "")
        if dt:
            return str(dt)
    return datetime.now().strftime("%Y-%m-%d")
