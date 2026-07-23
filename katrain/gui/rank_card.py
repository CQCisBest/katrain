import math

from kivy.properties import StringProperty
from kivymd.uix.boxlayout import MDBoxLayout

from katrain.gui.kivyutils import BackgroundMixin


class RankCard(MDBoxLayout, BackgroundMixin):
    """实时棋力评估卡片，根据 KataGo 分析数据估算棋手段位。"""

    info_b = StringProperty("--")
    info_w = StringProperty("--")

    def update_rank(self, game):
        if not game or not game.root:
            self._clear()
            return

        total_moves = {"B": 0, "W": 0}
        with_analysis = {"B": 0, "W": 0}
        with_points_lost = {"B": 0, "W": 0}
        points_lost_vals = {"B": [], "W": []}
        top1_matches = {"B": 0, "W": 0}

        node = game.root
        while node:
            if node.depth > 0:
                player = node.player
                if player in ("B", "W"):
                    total_moves[player] += 1

                    if node.analysis_exists:
                        with_analysis[player] += 1

                        pl = node.points_lost
                        if pl is not None:
                            points_lost_vals[player].append(max(0.0, pl))
                            with_points_lost[player] += 1

                        if self._is_top1(node):
                            top1_matches[player] += 1

            if node.children:
                node = node.ordered_children[0]
            else:
                break

        self._display(stats={
            p: {
                "total": total_moves[p],
                "analyzed": with_analysis[p],
                "valid": with_points_lost[p],
                "points": points_lost_vals[p],
                "top1": top1_matches[p],
            }
            for p in ("B", "W")
        })

    def _is_top1(self, node):
        move = node.move
        if move is None:
            return False
        parent = node.parent
        if not parent or not parent.analysis_complete:
            return False
        cands = parent.candidate_moves
        if not cands:
            return False
        return str(move.gtp()).upper() == str(cands[0]["move"]).upper()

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

    def _display(self, stats):
        for player, attr in [("B", "info_b"), ("W", "info_w")]:
            s = stats[player]

            if s["total"] == 0:
                setattr(self, attr, "--")
                continue

            if s["analyzed"] == 0:
                setattr(self, attr, f"(等待分析...  {s['total']}手)")
                continue

            if s["valid"] == 0:
                setattr(self, attr,
                    f"(等待分析...  {s['analyzed']}/{s['total']}手)")
                continue

            pts = s["points"]
            avg_loss = sum(pts) / len(pts)
            top1_rate = s["top1"] / len(pts) * 100
            elo = int(3000 - 1500 * math.sqrt(avg_loss))
            label = self._elo_to_label(elo)

            if s["valid"] < s["total"]:
                hand_str = f"{s['valid']}/{s['total']}手"
            else:
                hand_str = f"{s['valid']}手"

            text = (
                f"{label}  (ELO {elo})    "
                f"失分:{avg_loss:.2f}  首选:{top1_rate:.0f}%  {hand_str}"
            )
            setattr(self, attr, text)

    def _clear(self):
        self.info_b = "--"
        self.info_w = "--"
