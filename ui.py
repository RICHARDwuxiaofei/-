# ui.py - 德州扑克图形界面（中文、积分存档、玩家在下方）
import tkinter as tk
import math, json, os
from typing import List, Optional
from cards import Card, Suit
from game import GameEngine, GamePhase

# 颜色常量
C_GREEN = "#1a6b3c"
C_DGREEN = "#0d4a28"
C_FELT = "#1e7a45"
C_GOLD = "#ffd700"
C_WHITE = "#ffffff"
C_BLACK = "#000000"
C_RED = "#cc0000"
C_GRAY = "#888888"
C_LGRAY = "#dddddd"
C_DARK = "#222222"
C_BTN = "#4a90d9"
C_BTN_FOLD = "#d94a4a"
C_BTN_BET = "#4ad94a"
C_BTN_ALLIN = "#ff6600"
C_POT = "#ffaa00"
C_CARD_W = 65
C_CARD_H = 90

SAVE_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "save.dat")


class PokerUI:
    """德州扑克 UI 主类"""

    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("德州扑克 - Texas Hold'em")
        self.root.geometry("1200x800")
        self.root.minsize(1000, 700)
        self.root.configure(bg=C_DARK)

        self.game: Optional[GameEngine] = None
        self._bot_processing = False
        self._raise_value = 0

        self._show_start_screen()

    # ============================================
    # 存档管理
    # ============================================
    def _save_game(self):
        """自动存档"""
        if not self.game:
            return
        try:
            data = {
                "human_chips": self.game.human.chips,
                "bot_chips": {p.name: p.chips for p in self.game.players if p.is_bot and p.is_playing},
                "num_bots": len([p for p in self.game.players if p.is_bot]),
                "starting_chips": self.game.starting_chips,
                "hand_num": self.game.hand_num,
            }
            with open(SAVE_FILE, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    def _load_save(self) -> Optional[dict]:
        """读取存档"""
        try:
            if os.path.exists(SAVE_FILE):
                with open(SAVE_FILE, "r", encoding="utf-8") as f:
                    return json.load(f)
        except Exception:
            pass
        return None

    def _clear_save(self):
        """清除存档"""
        try:
            if os.path.exists(SAVE_FILE):
                os.remove(SAVE_FILE)
        except Exception:
            pass

    def _continue_game(self, save_data: dict):
        """读取存档继续游戏"""
        n = save_data.get("num_bots", 5)
        c = save_data.get("starting_chips", 1000)
        hand_num = save_data.get("hand_num", 0)

        for w in self.root.winfo_children():
            w.destroy()
        self.root.configure(bg=C_DGREEN)

        self.game = GameEngine("你", n, c)
        # 恢复筹码
        saved_bot = save_data.get("bot_chips", {})
        for p in self.game.players:
            if p.is_bot:
                if p.name in saved_bot:
                    p.chips = saved_bot[p.name]
                else:
                    p.chips = 0  # 已出局
            elif p == self.game.human:
                p.chips = save_data.get("human_chips", c)

        self.game.hand_num = hand_num
        self._build_ui()
        self._update_ui()
        self._add_log(f"读取存档，继续第 {hand_num} 手")
        self.root.after(100, self._start_hand)

    # ============================================
    # 开始界面
    # ============================================
    def _show_start_screen(self):
        for w in self.root.winfo_children():
            w.destroy()

        frame = tk.Frame(self.root, bg=C_DARK)
        frame.place(relx=0.5, rely=0.5, anchor='center')

        tk.Label(frame, text="♠ 德州扑克 ♥",
                 font=("Arial", 44, "bold"), fg=C_GOLD, bg=C_DARK).pack(pady=(0, 5))
        tk.Label(frame, text="Texas Hold'em",
                 font=("Arial", 14), fg=C_WHITE, bg=C_DARK).pack(pady=(0, 30))

        # Bot 数量
        row1 = tk.Frame(frame, bg=C_DARK)
        row1.pack(pady=6)
        tk.Label(row1, text="电脑玩家数:", font=("Arial", 13),
                 fg=C_WHITE, bg=C_DARK).pack(side=tk.LEFT, padx=10)
        self._bot_var = tk.IntVar(value=5)
        tk.Spinbox(row1, from_=1, to=9, width=4, font=("Arial", 13),
                   textvariable=self._bot_var).pack(side=tk.LEFT)

        # 起始筹码
        row2 = tk.Frame(frame, bg=C_DARK)
        row2.pack(pady=6)
        tk.Label(row2, text="起始筹码:", font=("Arial", 13),
                 fg=C_WHITE, bg=C_DARK).pack(side=tk.LEFT, padx=10)
        self._chips_var = tk.IntVar(value=1000)
        tk.Spinbox(row2, from_=200, to=10000, increment=200, width=6,
                   font=("Arial", 13), textvariable=self._chips_var).pack(side=tk.LEFT)

        # 新游戏按钮
        btn_frame = tk.Frame(frame, bg=C_DARK)
        btn_frame.pack(pady=10)

        tk.Button(btn_frame, text="  开始新游戏  ", font=("Arial", 16, "bold"),
                  bg=C_BTN, fg=C_WHITE, padx=20, pady=6,
                  command=self._start_game).pack(side=tk.LEFT, padx=8)

        # 如果有存档，显示继续游戏按钮
        save_data = self._load_save()
        if save_data:
            human_chips = save_data.get("human_chips", 0)
            hand_num = save_data.get("hand_num", 0)
            tk.Button(btn_frame, text=f"  继续游戏 (第{hand_num}手, ${human_chips})  ",
                      font=("Arial", 14, "bold"),
                      bg=C_GOLD, fg=C_BLACK, padx=20, pady=6,
                      command=lambda: self._continue_game(save_data)).pack(side=tk.LEFT, padx=8)

        # 规则说明
        rules = ("规则说明:\n"
                 "• 标准无限注德州扑克 (No-Limit Hold'em)\n"
                 "• 自动下大小盲注，庄位轮流\n"
                 "• 筹码归零即出局\n"
                 "• 快捷键: F-弃牌 C-过牌 A-全下 Space-跟注 Enter-加注")
        tk.Label(frame, text=rules, font=("Arial", 10),
                 fg=C_GRAY, bg=C_DARK, justify=tk.LEFT).pack(pady=5)

    # ============================================
    # 游戏界面构建
    # ============================================
    def _start_game(self):
        n = self._bot_var.get()
        c = self._chips_var.get()
        self._clear_save()

        for w in self.root.winfo_children():
            w.destroy()
        self.root.configure(bg=C_DGREEN)

        self._raise_value = c // 20
        self.game = GameEngine("你", n, c)
        self._build_ui()
        self.root.after(100, self._start_hand)

    def _build_ui(self):
        # 布局: top栏, canvas桌, bottom控制区, 右侧日志
        self.root.grid_columnconfigure(0, weight=1)
        self.root.grid_rowconfigure(1, weight=1)

        # 顶部信息栏
        top = tk.Frame(self.root, bg=C_DARK, height=45)
        top.grid(row=0, column=0, sticky='ew', padx=8, pady=(4, 0))
        top.grid_propagate(False)

        self._lbl_hand = tk.Label(top, font=("Arial", 11, "bold"), fg=C_GOLD, bg=C_DARK)
        self._lbl_hand.pack(side=tk.LEFT, padx=12)

        self._lbl_pot = tk.Label(top, font=("Arial", 15, "bold"), fg=C_POT, bg=C_DARK)
        self._lbl_pot.pack(side=tk.LEFT, padx=30)

        self._lbl_phase = tk.Label(top, font=("Arial", 11), fg=C_LGRAY, bg=C_DARK)
        self._lbl_phase.pack(side=tk.LEFT, padx=20)

        # 右侧消息日志
        right = tk.Frame(self.root, bg=C_DARK, width=200)
        right.grid(row=1, column=1, rowspan=2, sticky='ns', padx=(0, 4), pady=4)
        right.grid_propagate(False)

        tk.Label(right, text="消息记录", font=("Arial", 10, "bold"),
                 fg=C_GOLD, bg=C_DARK).pack(pady=(6, 2))
        self._log = tk.Text(right, width=26, height=40, bg=C_DARK, fg=C_LGRAY,
                            font=("Consolas", 9), relief=tk.FLAT, state=tk.DISABLED)
        self._log.pack(fill=tk.BOTH, expand=True)
        scroll = tk.Scrollbar(self._log)
        scroll.pack(side=tk.RIGHT, fill=tk.Y)
        self._log.config(yscrollcommand=scroll.set)
        scroll.config(command=self._log.yview)

        # 牌桌画布
        self._canvas_frame = tk.Frame(self.root, bg=C_FELT, relief=tk.SUNKEN, bd=4)
        self._canvas_frame.grid(row=1, column=0, sticky='nsew', padx=8, pady=4)

        self._canvas = tk.Canvas(self._canvas_frame, bg=C_FELT, highlightthickness=0)
        self._canvas.pack(fill=tk.BOTH, expand=True)

        # 底部操作区
        bottom = tk.Frame(self.root, bg=C_DARK, height=115)
        bottom.grid(row=2, column=0, sticky='ew', padx=8, pady=(0, 4))
        bottom.grid_propagate(False)

        # 左: 玩家手牌 + 筹码
        left = tk.Frame(bottom, bg=C_DARK)
        left.pack(side=tk.LEFT, padx=8)

        self._card_frames = []
        for i in range(2):
            f = tk.Frame(left, bg=C_WHITE, width=C_CARD_W, height=C_CARD_H,
                         relief=tk.RAISED, bd=2)
            f.pack(side=tk.LEFT, padx=4)
            f.pack_propagate(False)
            lbl = tk.Label(f, font=("Arial", 18, "bold"), bg=C_WHITE, fg=C_BLACK)
            lbl.pack(expand=True)
            self._card_frames.append(lbl)

        self._lbl_chips = tk.Label(left, font=("Arial", 12, "bold"),
                                   fg=C_GOLD, bg=C_DARK)
        self._lbl_chips.pack(side=tk.LEFT, padx=15)

        # 中: 操作按钮
        center = tk.Frame(bottom, bg=C_DARK)
        center.pack(side=tk.LEFT, expand=True)

        self._btn_fold = tk.Button(center, text="弃牌 (F)", font=("Arial", 11),
                                   bg=C_BTN_FOLD, fg=C_WHITE, width=7,
                                   state=tk.DISABLED, command=lambda: self._human_act('fold'))
        self._btn_fold.pack(side=tk.LEFT, padx=3)

        self._btn_check = tk.Button(center, text="过牌 (C)", font=("Arial", 11),
                                    bg=C_BTN, fg=C_WHITE, width=7,
                                    state=tk.DISABLED, command=lambda: self._human_act('check'))
        self._btn_check.pack(side=tk.LEFT, padx=3)

        self._btn_call = tk.Button(center, text="跟注", font=("Arial", 11),
                                   bg=C_BTN, fg=C_WHITE, width=8,
                                   state=tk.DISABLED, command=lambda: self._human_act('call'))
        self._btn_call.pack(side=tk.LEFT, padx=3)

        self._btn_raise = tk.Button(center, text="加注", font=("Arial", 11),
                                    bg=C_BTN_BET, fg=C_WHITE, width=7,
                                    state=tk.DISABLED, command=lambda: self._human_act('raise'))
        self._btn_raise.pack(side=tk.LEFT, padx=3)

        self._btn_allin = tk.Button(center, text="全下 (A)", font=("Arial", 11),
                                    bg=C_BTN_ALLIN, fg=C_WHITE, width=7,
                                    state=tk.DISABLED, command=lambda: self._human_act('all_in'))
        self._btn_allin.pack(side=tk.LEFT, padx=3)

        self._btn_next = tk.Button(center, text=" 下一局 ", font=("Arial", 10, "bold"),
                                   bg=C_GOLD, fg=C_BLACK, width=8,
                                   state=tk.DISABLED, command=self._next_hand)
        self._btn_next.pack(side=tk.LEFT, padx=8)

        self._btn_menu = tk.Button(center, text="菜单", font=("Arial", 9),
                                   bg=C_DARK, fg=C_LGRAY, width=5,
                                   command=self._show_start_screen)
        self._btn_menu.pack(side=tk.LEFT, padx=6)

        # 右: 加注滑块
        right2 = tk.Frame(bottom, bg=C_DARK)
        right2.pack(side=tk.RIGHT, padx=8)

        self._lbl_slider = tk.Label(right2, text="加注额:", font=("Arial", 9),
                                    fg=C_WHITE, bg=C_DARK)
        self._lbl_slider.pack()

        self._slider_var = tk.IntVar(value=20)
        self._slider = tk.Scale(right2, from_=10, to=1000, orient=tk.HORIZONTAL,
                                variable=self._slider_var, length=140,
                                bg=C_DARK, fg=C_WHITE, troughcolor=C_DGREEN,
                                highlightthickness=0)
        self._slider.pack()
        self._slider_var.trace_add('write', lambda *a: self._update_raise_btn())

    # ============================================
    # 游戏流程
    # ============================================
    def _start_hand(self):
        if not self.game:
            return
        if not self.game.human.is_playing:
            self._show_game_over()
            return
        playing = [p for p in self.game.players if p.is_playing]
        if len(playing) < 2:
            self._show_game_over()
            return

        self._btn_next.config(state=tk.DISABLED)
        self.game.start_new_hand()
        self._update_ui()
        self._process_bot_turns()

    def _next_hand(self):
        if self.game and self.game.phase == GamePhase.ROUND_OVER:
            self._save_game()  # 每手结束自动存档
            self._start_hand()

    def _human_act(self, action: str):
        if not self.game or not self.game.waiting_for_human or self.game.human_action_ready:
            return

        amt = 0
        if action == 'raise':
            amt = self._slider_var.get()
        elif action == 'all_in':
            amt = self.game.human.chips

        self.game.execute_human_action(action, amt)
        self._update_ui()

        if self.game.phase not in (GamePhase.ROUND_OVER, GamePhase.SHOWDOWN):
            self.root.after(150, self._process_bot_turns)

    def _process_bot_turns(self):
        if not self.game:
            return
        if self.game.phase in (GamePhase.ROUND_OVER, GamePhase.SHOWDOWN, GamePhase.WAITING):
            self._update_ui()
            return
        if self.game.waiting_for_human:
            self._update_ui()
            return
        if self._bot_processing:
            return

        self._bot_processing = True

        def step():
            if not self.game:
                self._bot_processing = False
                return
            if self.game.phase in (GamePhase.ROUND_OVER, GamePhase.SHOWDOWN):
                self._update_ui()
                self._bot_processing = False
                return
            if self.game.waiting_for_human:
                self._update_ui()
                self._bot_processing = False
                return

            player = self.game.players[self.game.current_player_idx]
            if player.folded or player.all_in or not player.is_bot:
                self._bot_processing = False
                return

            self.game._process_turns()
            self._update_ui()

            if self.game.phase in (GamePhase.ROUND_OVER, GamePhase.SHOWDOWN):
                self._bot_processing = False
                self._update_ui()
                return
            if not self.game.waiting_for_human:
                self.root.after(250, step)
            else:
                self._bot_processing = False
                self._update_ui()

        self.root.after(200, step)

    # ============================================
    # UI 更新
    # ============================================
    def _update_ui(self):
        if not self.game:
            return
        g = self.game
        self._update_top(g)
        self._update_canvas(g)
        self._update_hand(g)
        self._update_buttons(g)
        self._update_log(g)
        self.root.title(f"德州扑克 - 第{g.hand_num}手 | 底池: {g.pot}")

    def _update_top(self, g):
        phases = {GamePhase.PREFLOP: "翻牌前", GamePhase.FLOP: "翻牌",
                  GamePhase.TURN: "转牌", GamePhase.RIVER: "河牌",
                  GamePhase.SHOWDOWN: "摊牌", GamePhase.ROUND_OVER: "本局结束",
                  GamePhase.WAITING: "等待中"}

        dealer = g.players[g.dealer_idx].name
        self._lbl_hand.config(text=f"第{g.hand_num}手 | 庄家: {dealer}")
        self._lbl_pot.config(text=f"底池: {g.pot}")
        self._lbl_phase.config(text=phases.get(g.phase, ""))

    def _update_canvas(self, g):
        cv = self._canvas
        cv.delete("all")

        w = cv.winfo_width()
        h = cv.winfo_height()
        if w < 50 or h < 50:
            w, h = 600, 360

        # 牌桌椭圆
        margin = 35
        cv.create_oval(margin, margin, w - margin, h - margin,
                       fill=C_GREEN, outline=C_DGREEN, width=3)

        # 公牌（居中）
        cards = g.community_cards
        if cards:
            tw = len(cards) * (C_CARD_W + 6) - 6
            sx = (w - tw) // 2
            cy = h // 2
            for i, card in enumerate(cards):
                x = sx + i * (C_CARD_W + 6)
                self._draw_card(cv, x, cy - C_CARD_H // 2, card)
        else:
            cv.create_text(w // 2, h // 2, text="公牌区",
                           font=("Arial", 12), fill=C_WHITE)

        # 玩家布局：玩家在下方，Bot 分布在周围
        playing = [p for p in g.players if p.is_playing]
        cx, cy = w // 2, h // 2
        rx, ry = w // 2 - 70, max(55, h // 2 - 55)

        # 先画玩家（最下方）
        human_idx = None
        bots = []
        for i, p in enumerate(playing):
            if p == g.human:
                human_idx = i
            else:
                bots.append(p)

        # 玩家在底部中心（角度 90°）
        if g.human.is_playing and human_idx is not None:
            px = cx
            py = cy + ry * 0.95  # 椭圆底部
            self._draw_player_card(cv, g, g.human, px, py)

        # Bot 分布在四周（上方和两侧）
        n_bots = len(bots)
        for i, bot in enumerate(bots):
            # 角度范围: -150° 到 30°（上半部分），留出底部给玩家
            if n_bots <= 1:
                angle = -90  # 正上方
            elif n_bots <= 3:
                angle = -150 + (i / (n_bots - 1 if n_bots > 1 else 1)) * 120
            else:
                angle = -160 + (i / (n_bots - 1 if n_bots > 1 else 1)) * 140

            rad = math.radians(angle)
            px = cx + rx * 0.9 * math.cos(rad)
            py = cy + ry * 0.9 * math.sin(rad)

            self._draw_player_card(cv, g, bot, px, py)

    def _draw_player_card(self, cv, g, p, px, py):
        """画一个玩家的信息卡片"""
        is_current = (g.players.index(p) == g.current_player_idx)
        is_dealer = (g.players.index(p) == g.dealer_idx)
        is_human = (p == g.human)

        bg = "#2a8b4c" if (is_current and not p.folded) else C_DGREEN
        pw, ph = 120, 75 if not is_human else 80

        # 玩家卡片背景
        cv.create_rectangle(px - pw // 2, py - ph // 2,
                            px + pw // 2, py + ph // 2,
                            fill=bg, outline=C_GOLD if (is_current and not p.folded) else C_DARK,
                            width=2 if (is_current and not p.folded) else 1)

        # 名字
        name = "你" if is_human else p.name
        cv.create_text(px, py - (ph // 2 - 14), text=name,
                       font=("Arial", 9, "bold"), fill=C_GOLD)

        # 庄家标记
        if is_dealer:
            cv.create_text(px + pw // 2 - 4, py - ph // 2 + 4, text="D",
                           font=("Arial", 8, "bold"), fill=C_GOLD, anchor='ne')

        # 筹码
        cv.create_text(px, py - 2, text=f"${p.chips}",
                       font=("Arial", 9), fill=C_GOLD)

        # 状态
        if p.folded:
            cv.create_text(px, py + 16, text="弃牌",
                           font=("Arial", 8), fill=C_GRAY)
        elif p.all_in:
            cv.create_text(px, py + 16, text="ALL-IN",
                           font=("Arial", 8, "bold"), fill=C_RED)
        elif p.last_action:
            cv.create_text(px, py + 16, text=p.last_action,
                           font=("Arial", 8), fill=C_LGRAY)

        # 如果是玩家，显示底牌（在卡片下方额外区域）
        if is_human and p.hand:
            cv.create_text(px, py + ph // 2 - 58, text=f"{p.hand[0]} {p.hand[1]}",
                           font=("Arial", 10, "bold"), fill=C_WHITE)

        # Bot 底牌（摊牌时显示）
        if p.is_bot and not p.folded and p.hand:
            show = g.phase in (GamePhase.SHOWDOWN, GamePhase.ROUND_OVER)
            if show:
                cv.create_text(px, py - ph // 2 + 30, text=f"{p.hand[0]} {p.hand[1]}",
                               font=("Arial", 8, "bold"), fill=C_WHITE)
            else:
                cv.create_text(px, py - ph // 2 + 30, text="[?] [?]",
                               font=("Arial", 9), fill=C_GRAY)

        # Bot 下注额显示
        if p.hand_bet > 0 and not p.folded:
            cv.create_text(px, py + ph // 2 - 8, text=f"bet:${p.hand_bet}",
                           font=("Arial", 7), fill=C_LGRAY)

    def _draw_card(self, cv, x, y, card: Card):
        cv.create_rectangle(x, y, x + C_CARD_W, y + C_CARD_H,
                            fill=C_WHITE, outline=C_BLACK, width=1)
        color = C_RED if card.suit in (Suit.HEARTS, Suit.DIAMONDS) else C_BLACK
        rn = card.rank_name
        ss = str(card.suit)

        cv.create_text(x + 7, y + 7, text=rn,
                       font=("Arial", 12, "bold"), fill=color, anchor='nw')
        cv.create_text(x + C_CARD_W // 2, y + C_CARD_H // 2, text=ss,
                       font=("Arial", 26), fill=color)
        cv.create_text(x + C_CARD_W - 7, y + C_CARD_H - 7, text=rn,
                       font=("Arial", 12, "bold"), fill=color, anchor='se')

    def _update_hand(self, g):
        if not g.human.hand:
            for lbl in self._card_frames:
                lbl.config(text="", fg=C_BLACK, bg=C_WHITE)
            return
        for i, card in enumerate(g.human.hand):
            if i < len(self._card_frames):
                color = C_RED if card.suit in (Suit.HEARTS, Suit.DIAMONDS) else C_BLACK
                self._card_frames[i].config(text=f"{card.rank_name}{card.suit}", fg=color)
        self._lbl_chips.config(text=f"筹码: {g.human.chips}")

    def _update_buttons(self, g):
        self._btn_fold.config(state=tk.DISABLED)
        self._btn_check.config(state=tk.DISABLED)
        self._btn_call.config(state=tk.DISABLED)
        self._btn_raise.config(state=tk.DISABLED)
        self._btn_allin.config(state=tk.DISABLED)
        self._btn_next.config(state=tk.DISABLED)

        if g.phase == GamePhase.ROUND_OVER:
            self._btn_next.config(state=tk.NORMAL)
            return
        if not g.waiting_for_human:
            return

        actions = g.get_human_actions()
        for a_id, a_label, a_min in actions:
            if a_id == 'fold':
                self._btn_fold.config(state=tk.NORMAL)
            elif a_id == 'check':
                self._btn_check.config(state=tk.NORMAL)
            elif a_id == 'call':
                self._btn_call.config(state=tk.NORMAL, text=a_label)
            elif a_id == 'bet':
                self._btn_raise.config(state=tk.NORMAL, text=a_label)
                self._setup_slider(a_min, g.human.chips)
            elif a_id == 'raise':
                self._btn_raise.config(state=tk.NORMAL, text="加注")
                self._setup_slider(a_min, g.human.chips + g.human.hand_bet)
            elif a_id == 'all_in':
                self._btn_allin.config(state=tk.NORMAL)

    def _setup_slider(self, lo, hi):
        self._slider.config(from_=lo, to=hi)
        if self._slider_var.get() < lo:
            self._slider_var.set(lo)
        if self._slider_var.get() > hi:
            self._slider_var.set(hi)

    def _update_raise_btn(self):
        v = self._slider_var.get()
        self._btn_raise.config(text=f"加注 {v}")

    def _update_log(self, g):
        self._log.config(state=tk.NORMAL)
        m = "\n".join(g.messages[-40:])
        self._log.delete("1.0", tk.END)
        self._log.insert("1.0", m)
        self._log.see(tk.END)
        self._log.config(state=tk.DISABLED)

    # ============================================
    # 游戏结束
    # ============================================
    def _show_game_over(self):
        self._add_log("=== 游戏结束 ===")
        winner = self.game.get_winner() if self.game else None
        if winner:
            self._add_log(f"最终赢家: {winner.name} (${winner.chips})")
        self._clear_save()
        self._btn_next.config(state=tk.DISABLED)
        tk.Button(self.root, text="  返回主菜单  ", font=("Arial", 14, "bold"),
                  bg=C_BTN, fg=C_WHITE,
                  command=self._show_start_screen).place(relx=0.5, rely=0.5, anchor='center')

    def _add_log(self, msg):
        if self.game:
            self.game.add_message(msg)
        self._update_log(self.game)

    # ============================================
    # 键盘快捷键
    # ============================================
    def setup_shortcuts(self):
        def bind(key, aid):
            def cb(e):
                if self.game and self.game.waiting_for_human:
                    self._human_act(aid)
            self.root.bind(key, cb)

        bind('f', 'fold')
        bind('c', 'check')
        bind('a', 'all_in')
        self.root.bind('<Return>', lambda e: self._human_act('raise')
                       if self._btn_raise['state'] == tk.NORMAL else None)
        self.root.bind('<space>', lambda e: self._human_act('call')
                       if self._btn_call['state'] == tk.NORMAL
                       else self._human_act('check'))


def run_game():
    root = tk.Tk()
    app = PokerUI(root)
    app.setup_shortcuts()
    root.mainloop()


if __name__ == "__main__":
    run_game()