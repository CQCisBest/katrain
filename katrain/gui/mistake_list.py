from kivy.properties import NumericProperty, ObjectProperty, StringProperty
from kivy.uix.behaviors import ButtonBehavior
from kivy.uix.image import Image
from kivy.uix.label import Label
from kivymd.app import MDApp
from kivymd.uix.boxlayout import MDBoxLayout

from katrain.core.game_node import GameNode
from katrain.gui.kivyutils import BackgroundMixin
from katrain.gui.theme import Theme


class MistakeRow(ButtonBehavior, MDBoxLayout):
    """可点击的恶手条目 — 石子图标 + 详情"""

    target_node = ObjectProperty(None)

    def __init__(self, icon_src, text, node, **kwargs):
        super().__init__(
            orientation='horizontal',
            size_hint_y=None,
            height=30,
            spacing=6,
            padding=(4, 0),
            **kwargs,
        )
        self.target_node = node

        self.add_widget(Image(
            source=icon_src,
            mipmap=True,
            size_hint=(None, None),
            size=(16, 16),
            pos_hint={'center_y': 0.5},
        ))
        lbl = Label(
            text=text,
            markup=True,
            font_name=Theme.DEFAULT_FONT,
            font_size=13,
            color=(0.85, 0.85, 0.85, 1),
            halign='left',
            valign='middle',
            size_hint_x=1,
        )
        lbl.bind(width=lambda inst, v: setattr(inst, 'text_size', (v, None)))
        self.add_widget(lbl)

    def on_press(self):
        gui = MDApp.get_running_app().gui
        if gui and gui.game and self.target_node:
            gui.game.set_current_node(self.target_node)
            gui.update_state()


class MistakeList(MDBoxLayout, BackgroundMixin):
    """恶手列表面板 — 竖版，每行显示一手恶手详情"""

    threshold = NumericProperty(10)
    detail_text = StringProperty("")

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.bind(threshold=self._on_threshold_change)

    def _on_threshold_change(self, *args):
        gui = MDApp.get_running_app().gui
        if gui and gui.game:
            self.update_mistakes(gui.game)

    def update_mistakes(self, game):
        
        # if not game or not game.root:
        #     self.ids.items_box.clear_widgets()
        #     self.detail_text = ""
        #     return

        # mistakes = self._collect_mistakes(game)
        # self.ids.items_box.clear_widgets()

        # if not mistakes:
        #     self.ids.items_box.add_widget(Label(
        #         text="没有超过阈值的恶手",
        #         font_name=Theme.DEFAULT_FONT,
        #         font_size=14,
        #         color=(0.7, 0.7, 0.7, 0.8),
        #         size_hint_y=None,
        #         height=30,
        #     ))
        #     self.detail_text = ""
        #     return

        # for node, pts_lost, wr_lost, top_move in mistakes:
        #     row = self._build_row(node, pts_lost, wr_lost, top_move)
        #     self.ids.items_box.add_widget(row)

        # self.detail_text = f"共 {len(mistakes)} 处恶手，点击跳转"
        pass

    def _collect_mistakes(self, game):
        mistakes = []
        node = game.root
        while node:
            if node.depth > 0 and node.analysis_exists:
                pl = node.points_lost
                if pl is not None and pl > self.threshold:
                    wr_lost = 0.0
                    if node.parent and node.parent.analysis_exists:
                        wr_parent = node.parent.winrate or 0.5
                        wr_node = node.winrate or 0.5
                        wr_lost = GameNode.player_sign(node.player) * (wr_parent - wr_node)

                    top_move = ""
                    if node.parent and node.parent.analysis_complete:
                        cands = node.parent.candidate_moves
                        if cands and cands[0]["move"] != node.move.gtp():
                            top_move = cands[0]["move"]

                    mistakes.append((node, pl, wr_lost, top_move))

            if node.children:
                node = node.ordered_children[0]
            else:
                break
        return mistakes

    def _build_row(self, node, pts_lost, wr_lost, top_move):
        player = node.player
        icon_src = 'black_circle.png' if player == 'B' else 'white_circle.png'
        gtp = node.move.gtp() if node.move else "?"

        # 失分颜色
        if pts_lost >= 10:
            loss_color = "ff4444"
        elif pts_lost >= 5:
            loss_color = "ff8844"
        elif pts_lost >= 2:
            loss_color = "ffbb44"
        else:
            loss_color = "cccc44"

        # 胜率颜色
        if abs(wr_lost) > 0.5:
            wr_color = "ff6666" if wr_lost > 0 else "44cc44"
            wr_part = f"[color={wr_color}]{wr_lost:+.0f}%[/color]"
        else:
            wr_part = ""

        # 推荐着法
        rec_part = f"→{top_move}" if top_move else ""

        text = (
            f"[b]第{node.depth}手 {gtp}[/b]  "
            f"失[color={loss_color}]{pts_lost:.1f}[/color]目"
        )
        if wr_part:
            text += f"  胜率{wr_part}"
        if rec_part:
            text += f"  {rec_part}"

        return MistakeRow(icon_src=icon_src, text=text, node=node)
