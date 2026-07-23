import sys
import os

# 1. 确保将项目根目录加入到 Python 模块搜索路径
project_root = os.path.dirname(os.path.abspath(__file__))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

import math
import time
import glob
import re
from katrain.core.engine import KataGoEngine
from katrain.core.game import Game
from katrain.core.game_node import GameNode, Move
from katrain.core.utils import find_package_resource

def get_real_katago_path():
    """自动扫描并获取正确的 KataGo 可执行文件路径"""
    user_katrain_dir = os.path.expanduser(r"~\.katrain")
    exe_files = glob.glob(os.path.join(user_katrain_dir, "**", "*.exe"), recursive=True)
    for exe in exe_files:
        if "katago" in os.path.basename(exe).lower():
            return exe
            
    try:
        resource_exe = find_package_resource("katrain/katago/katago.exe")
        if os.path.exists(resource_exe):
            return resource_exe
    except Exception:
        pass

    return "katago"

def get_default_model_path():
    """自动查找 KaTrain 自带的模型文件"""
    user_katrain_dir = os.path.expanduser(r"~\.katrain")
    models = glob.glob(os.path.join(user_katrain_dir, "**", "*.bin.gz"), recursive=True)
    if not models:
        models = glob.glob(os.path.join(project_root, "**", "*.bin.gz"), recursive=True)
    return models[0] if models else ""

def get_real_config_path():
    """严格确保只返回具体的 .cfg 文件路径，绝不传文件夹"""
    possible_paths = [
        os.path.join(project_root, "katrain", "config.cfg"),
        os.path.join(project_root, "config.cfg"),
        os.path.expanduser(r"~\.katrain\config.cfg")
    ]
    for path in possible_paths:
        if os.path.isfile(path):
            return os.path.abspath(path)
            
    cfg_files = glob.glob(os.path.join(project_root, "**", "*.cfg"), recursive=True)
    for cfg in cfg_files:
        if os.path.isfile(cfg):
            return os.path.abspath(cfg)
        
    return ""

class DummyKaTrain:
    """替身类：补充 Game 和 KataGoEngine 运行所需的全部属性与接口"""
    def __init__(self):
        self.game = None
        self._default_config = {
            "game/size": "19",
            "game/komi": 7.5,
            "game/handicap": 0,
            "game/rules": "chinese",
            "engine/max_visits": 400,
            "engine/fast_visits": 50,
        }

    def __call__(self, *args, **kwargs):
        pass

    def config(self, key, default=None):
        return self._default_config.get(key, default)

    def log(self, msg, level=None):
        print(f"[KaTrain Log]: {msg}")

    def debug(self, msg):
        pass

    def status_to_user(self, msg, level=None):
        pass

    def update_state(self, *args, **kwargs):
        pass

def parse_sgf_moves(sgf_text: str):
    """纯正则解析 SGF 文本，获取所有着法列表 [(player, coords_str)]"""
    pattern = re.compile(r";([BW])\[([a-s]{2})?\]")
    matches = pattern.findall(sgf_text)
    moves = []
    for player, coords in matches:
        moves.append((player, coords if coords else None))
    return moves

def load_game_from_sgf(sgf_path: str, dummy_katrain, engine):
    """全自动重建棋局节点树"""
    with open(sgf_path, "r", encoding="utf-8", errors="ignore") as f:
        sgf_text = f.read()

    game = Game(katrain=dummy_katrain, engine=engine)
    dummy_katrain.game = game

    if hasattr(game.root, "properties"):
        game.root.properties["RU"] = ["chinese"]
    
    try:
        game.rules = "chinese"
    except AttributeError:
        pass

    moves = parse_sgf_moves(sgf_text)
    board_size = game.board_size
    
    current_node = game.root
    for player, coords in moves:
        if coords:
            move_obj = Move.from_sgf(coords, player=player, board_size=board_size)
        else:
            move_obj = Move(coords=None, player=player)
            
        current_node = current_node.play(move_obj)

    return game

def get_main_branch_nodes(game: Game):
    """获取主干节点"""
    if hasattr(game, "main_timeline"):
        return game.main_timeline
    
    nodes = []
    curr = game.root
    while curr:
        nodes.append(curr)
        if curr.children:
            curr = curr.children[0]
        else:
            break
    return nodes

def is_top1_move(node: GameNode) -> bool:
    """安全判定当前落子是否匹配上一节点的 Top-1 推荐着法"""
    if hasattr(node, "is_top_move"):
        try:
            val = getattr(node, "is_top_move")
            if not callable(val):
                return bool(val)
        except Exception:
            pass
    
    parent = node.parent
    if not parent or not parent.analysis_exists:
        return False
        
    parent_analysis = parent.analysis.get("moves", {})
    if not parent_analysis:
        return False

    # 取出上一节点选点列表中的第一名 GTP 坐标
    best_move_gtp = next(iter(parent_analysis.keys()), None)
    if not best_move_gtp or not node.move:
        return False
        
    # 获取当前节点的 GTP 坐标字符串（注意 gtp 是方法！）
    try:
        if callable(getattr(node.move, "gtp", None)):
            current_gtp = node.move.gtp()
        elif hasattr(node.move, "gtp"):
            current_gtp = node.move.gtp
        else:
            current_gtp = str(node.move)
    except Exception:
        current_gtp = str(node.move)

    if not current_gtp:
        return False

    return str(current_gtp).upper() == str(best_move_gtp).upper()

def evaluate_game(sgf_path: str, model_path: str = None, katago_path: str = None, config_path: str = None):
    if not katago_path or katago_path == "katago":
        katago_path = get_real_katago_path()

    if not model_path:
        model_path = get_default_model_path()

    if config_path is None:
        config_path = get_real_config_path()

    print(f"正在启动 KataGo 引擎: {katago_path}")
    print(f"正在加载模型文件: {model_path}")
    print(f"正在读取配置文件: {config_path if config_path else '使用默认配置'}")

    engine_config = {
        "katago": katago_path,
        "model": model_path,
        "config": config_path,
        "max_visits": 800,
        "fast_visits": 50,
        "threads": 4,
        "max_time": 10.0,
        "wide_root_noise": 0.0,
        "_enable_ownership": True,
        "_enable_moves": True,
        "_max_visits": 400,
        "_fast_visits": 50,
    }

    dummy_katrain = DummyKaTrain()
    engine = KataGoEngine(katrain=dummy_katrain, config=engine_config)
    
    print(f"正在读取并解析棋谱文件: {sgf_path}")
    game = load_game_from_sgf(sgf_path, dummy_katrain, engine)

    main_nodes = get_main_branch_nodes(game)
    print(f"正在对整局棋进行 KataGo 分析 (共 {len(main_nodes)} 个节点)，请稍候...")

    if hasattr(game, "analyze_all_nodes"):
        game.analyze_all_nodes()
    else:
        for node in main_nodes:
            engine.request_analysis(node, callback=lambda *args, **kwargs: None, priority=10)

    while True:
        if hasattr(engine, "katago_process") and engine.katago_process and engine.katago_process.poll() is not None:
            print("\n[错误] KataGo 引擎进程崩溃，请检查引擎可执行文件。")
            break

        unbound = [n for n in main_nodes if n.depth > 0 and not n.analysis_exists]
        if not unbound:
            break
            
        completed = len(main_nodes) - len(unbound)
        print(f"\r分析进度: {completed}/{len(main_nodes)} 个节点...", end="", flush=True)
        time.sleep(0.5)

    print("\n分析完成，正在计算棋力指标...")

    # 分别初始化黑白双方的数据
    stats = {
        "B": {"points_lost": [], "top1_matches": 0, "moves": 0},
        "W": {"points_lost": [], "top1_matches": 0, "moves": 0}
    }

    for node in main_nodes:
        if node.depth == 0 or not node.analysis_exists:
            continue
            
        winrate = node.analysis.get("winrate", 0.5)
        # 过滤极端胜率阶段
        if winrate > 0.98 or winrate < 0.02:
            continue

        player = node.player  # 'B' 或 'W'
        if player not in stats:
            continue

        # 安全获取失分值
        points_lost = getattr(node, "points_lost", None)
        if points_lost is None and node.parent and node.parent.analysis_exists:
            parent_score = node.parent.analysis.get("scoreLead", 0)
            node_score = node.analysis.get("scoreLead", 0)
            # 考虑执黑执白交替：上一节点 scoreLead 是上一方的优势
            points_lost = (parent_score - node_score) if player == "B" else (node_score - parent_score)

        if points_lost is not None:
            capped_loss = max(0.0, min(points_lost, 8.0))
            stats[player]["points_lost"].append(capped_loss)
            stats[player]["moves"] += 1

        if is_top1_move(node):
            stats[player]["top1_matches"] += 1

    # 分别计算黑白双方指标
    engine.shutdown()
    result = {}
    for p, name in [("B", "黑棋 (Black)"), ("W", "白棋 (White)")]:
        p_moves = stats[p]["moves"]
        if p_moves == 0:
            result[p] = "无有效数据"
            continue
            
        avg_loss = sum(stats[p]["points_lost"]) / p_moves
        top1_rate = (stats[p]["top1_matches"] / p_moves) * 100
        estimated_elo = int(3000 - 1500 * math.sqrt(avg_loss))

        result[name] = {
            "estimated_elo": estimated_elo,
            "rank": elo_to_rank(estimated_elo),
            "avg_points_lost": round(avg_loss, 2),
            "top1_match_rate": f"{round(top1_rate, 1)}%",
            "analyzed_moves": p_moves
        }

    return result

def elo_to_rank(elo: int) -> str:
    if elo >= 2500: return "职业 / 弈城野狐 9D"
    elif elo >= 2200: return "业余 7D - 8D"
    elif elo >= 1800: return "业余 4D - 6D"
    elif elo >= 1400: return "业余 1D - 3D"
    elif elo >= 1000: return "强级位 (1K - 5K)"
    elif elo >= 600: return "中级位 (6K - 10K)"
    else: return "入门级位 (11K - 18K)"

if __name__ == "__main__":
    result = evaluate_game('JustGoGame0720.sgf')
    print("\n========== 棋力评估结果 ==========")
    print(result)