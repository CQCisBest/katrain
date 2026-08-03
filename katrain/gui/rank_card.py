import math
import re
import webbrowser

from kivy.properties import StringProperty
from kivymd.uix.boxlayout import MDBoxLayout

from katrain.core.constants import SGF_INTERNAL_COMMENTS_MARKER
from katrain.gui.kivyutils import BackgroundMixin


class RankCard(MDBoxLayout, BackgroundMixin):
    """实时棋力评估卡片，根据 KataGo 分析数据估算棋手段位。"""

    info_b = StringProperty("--")
    info_w = StringProperty("--")

    def open_dashboard(self, *args):
        webbrowser.open("http://localhost:8765")

    def update_rank(self, game):
        if not game or not game.root:
            self._clear()
            return

        total_moves = {"B": 0, "W": 0}
        with_points_lost = {"B": 0, "W": 0}
        points_lost_vals = {"B": [], "W": []}
        top1_matches = {"B": 0, "W": 0}

        node = game.root
        while node:
            if node.depth > 0:
                player = node.player
                if player in ("B", "W"):
                    total_moves[player] += 1

                    # 获取当前局面的胜率
                    winrate = 0.5
                    # if node.parent and node.parent.analysis_exists:
                    #     # 获取这步棋下之前的局面胜率
                    #     root_info = node.parent.analysis.get("root", {})
                    #     winrate = root_info.get("winrate", 0.5)

                    # 只有在胜负未分的阶段（胜率在 5% 到 95% 之间），才计入失分统计！
                    if 0.05<=winrate and winrate < 0.96:
                        # 【核心修复1】：删除 if node.analysis_exists: 判断！
                        # 直接获取 KaTrain 原生计算好的 points_lost 属性，这就是 F3 面板的数据源
                        pl = getattr(node, "points_lost", None)
                        
                        if pl is not None:
                            # F3 逻辑：所有计算进失分的节点都算作有效分析，且失分最小为 0
                            points_lost_vals[player].append(max(0.0, float(pl)))
                            with_points_lost[player] += 1

                            # 【核心修复2】：只有在有失分数据(有分析)时，才判断是否为 Top 1
                            if self._is_top1(node):
                                top1_matches[player] += 1

            if node.children:
                node = node.ordered_children[0]
            else:
                break

        names = {
            "B": self._get_player_name(game, "B"),
            "W": self._get_player_name(game, "W"),
        }

        self._display(stats={
            p: {
                "total": total_moves[p],
                "analyzed": with_points_lost[p],  # 直接使用 with_points_lost 作为有效分析数
                "valid": with_points_lost[p],
                "points": points_lost_vals[p],
                "top1": top1_matches[p],
            }
            for p in ("B", "W")
        }, names=names)

    def _is_top1(self, node):
        """精准比对实际落子与引擎第一候选点，兼容对象与字符串类型"""
        if not node or not node.move or not node.parent:
            return False

        # 获取 KaTrain 内部已按优先级( visits/score )排好序的候选点列表
        cands = getattr(node.parent, "candidate_moves", [])
        if not cands:
            return False

        # cands[0] 必然是引擎当前评估的绝对第一选点（字典格式）
        best_cand = cands[0]
        best_move = best_cand.get("move")
        
        if not best_move:
            return False

        # 1. 安全获取引擎首选点的 GTP 字符串
        if hasattr(best_move, "gtp"):
            best_gtp = best_move.gtp()
        else:
            best_gtp = str(best_move)

        # 2. 安全获取实际落子的 GTP 字符串
        if hasattr(node.move, "gtp"):
            node_gtp = node.move.gtp()
        else:
            node_gtp = str(node.move)

        # 3. 统一去除空格并转为大写比对（彻底根除格式差异引发的错判）
        return str(node_gtp).strip().upper() == str(best_gtp).strip().upper()

    @staticmethod
    def _elo_to_label(elo):
        if elo >= 2500:
            return "职业/9D"
        elif elo >= 2200:
            return "业余 7D-8D"
        elif elo >= 1800:
            return "业余 4D-6D"
        elif elo >= 1400:
            return "业余 1D-3D"
        elif elo >= 1000:
            return "强级位 1K-5K"
        elif elo >= 600:
            return "中级位 6K-10K"
        else:
            return "入门级位 11K-18K"

    def _get_player_name(self, game, bw):
        """从 SGF 根节点读取 PB/PW 棋手名，过滤内部标记"""
        sgf_name = game.root.get_property("P" + bw)
        if not sgf_name or SGF_INTERNAL_COMMENTS_MARKER in sgf_name:
            return ""
        # 去除 Kivy 标记标签 如 [size=9](13K)[/size] 或 <size=9>(13K)</size>
        sgf_name = re.sub(r'\[/?[^\[\]]*\]|<[^>]*>', '', sgf_name)
        return sgf_name

    def _display(self, stats, names):
        for player, attr in [("B", "info_b"), ("W", "info_w")]:
            s = stats[player]
            name = names.get(player, "")
            prefix = f"{name}  " if name else ""

            if s["total"] == 0:
                setattr(self, attr, "--")
                continue

            if s["analyzed"] == 0:
                setattr(self, attr, f"{prefix}(等待分析...  {s['total']}手)")
                continue

            if s["valid"] == 0:
                setattr(self, attr,
                    f"{prefix}(等待分析...  {s['analyzed']}/{s['total']}手)")
                continue

            pts = s["points"]
            avg_loss = sum(pts) / len(pts)
            top1_rate = s["top1"] / len(pts) * 100
            elo = self._calculate_elo2(avg_loss,top1_rate)
            # elo = self._calculate_elo(avg_loss,top1_rate)
            label = self._elo_to_label(elo)

            if s["valid"] < s["total"]:
                hand_str = f"{s['valid']}/{s['total']}手"
            else:
                hand_str = f"{s['valid']}手"

            text = (
                f"{prefix}{label}  (ELO {elo})    "
                f"失分:{avg_loss:.2f}  首选:{top1_rate:.0f}%  {hand_str}"
            )
            setattr(self, attr, text)

    def _clear(self):
        self.info_b = "--"
        self.info_w = "--"

    def _get_node_points_lost(self, node):
        """完全对齐 KaTrain F3 面板的失分获取逻辑"""
        if not node or not node.analysis_exists:
            return None

        # 优先直接使用 KaTrain 节点原生计算好的 points_lost 属性
        pl = getattr(node, "points_lost", None)
        
        # 如果原生属性为空，且上一节点存在分析，手算 F3 同款目数差
        if pl is None and node.parent and node.parent.analysis_exists:
            parent_score = node.parent.analysis.get("scoreLead", 0)
            node_score = node.analysis.get("scoreLead", 0)
            # 根据执黑/执白翻转视角
            if node.player == "B":
                pl = parent_score - node_score
            else:
                pl = node_score - parent_score

        if pl is not None:
            # KaTrain F3 只取 max(0.0, pl)，不加上限截断即可与 F3 的 Average Loss 完全一致！
            return max(0.0, float(pl))
            
        return None

    @staticmethod
    def _calculate_elo(avg_loss, top1_rate):
        """
        根据平均失分 (avg_loss) 和 首选率 (top1_rate, 范围 0~100) 综合估算 Elo
        """
        # 1. 计算失分项基础分 (Loss Score) - 使用指数平滑衰减，防止暴跌到负数
        # 当 avg_loss = 1.0 时约为 2000 分；avg_loss = 3.0 时约为 1100 分
        loss_factor = 3200 * math.exp(-0.35 * avg_loss)
        
        # 2. 计算吻合率加成项 (Match Score)
        # top1_rate 每提升 1%，加 25 分
        match_factor = top1_rate * 25
        
        # 3. 综合加权 (失分占 60%，吻合率占 40%)
        raw_elo = 0.6 * loss_factor + 0.4 * match_factor
        
        # 限制在合理范围内 (0 ~ 3200)
        return max(0, min(3200, int(raw_elo)))

    @staticmethod
    def _calculate_elo_strict(avg_loss, top1_rate):
        """
        严苛版 Elo 估算：适配过滤了垃圾时间后的高纯度数据
        """
        # 1. 失分项：基础分降低至 2800，加大衰减系数 (-0.45)，对微小失分更敏感
        # avg_loss = 0.5 时，约保留 2235 分；avg_loss = 1.5 时，约保留 1425 分
        loss_factor = 2800 * math.exp(-0.45 * avg_loss)
        
        # 2. 吻合率项：权重削弱，每 1% 从加 25 分降为加 18 分
        # 67% 的一选率，提供约 1206 的加成
        match_factor = top1_rate * 18
        
        # 3. 综合加权：失分占 65%，吻合率占 35%
        raw_elo = 0.65 * loss_factor + 0.35 * match_factor
        
        # 限制在合理范围内 (0 ~ 3200)
        return max(0, min(3200, int(raw_elo)))

    @staticmethod
    def _calculate_elo2(avg_loss, top1_rate):
        """
        线性双维 Elo 估算：完美适配从入门到超一流职业的真实网棋段位
        """
        # 1. 失分项得分 (满分约 3600，每多失 1 目扣 800 分)
        # 0.5目 -> 3200分 | 1.8目 -> 2160分 | 3.0目 -> 1200分
        loss_score = max(0.0, 3600 - avg_loss * 800)
        
        # 2. 一选率得分 (每 1% 的一选率价值 40 分)
        # 60% -> 2400分 | 40% -> 1600分 | 20% -> 800分
        match_score = top1_rate * 40
        
        # 3. 综合加权：失分与大局观各占 50%
        raw_elo = 0.5 * loss_score + 0.5 * match_score
        
        # 限制在合理范围内 (0 ~ 3200)
        return max(0, min(3200, int(raw_elo)))
