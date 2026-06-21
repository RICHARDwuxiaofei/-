# game.py - 德州扑克游戏引擎
import random
from enum import Enum
from typing import List, Tuple, Optional
from cards import Card, Deck
from evaluator import best_hand, compare_hands, best_hand_with_cards, hand_name, HandScore
from player import Player, Bot


class GamePhase(Enum):
    WAITING = 0
    PREFLOP = 1
    FLOP = 2
    TURN = 3
    RIVER = 4
    SHOWDOWN = 5
    ROUND_OVER = 6


class GameEngine:
    """德州扑克游戏引擎"""

    def __init__(self, human_name: str = "玩家", num_bots: int = 5, starting_chips: int = 1000):
        self.starting_chips = starting_chips
        self.deck = Deck()
        self.phase = GamePhase.WAITING

        # 创建玩家
        self.players: List[Player] = []
        self.players.append(Player(human_name, starting_chips, is_bot=False))
        for i in range(num_bots):
            bot_names = ["Alice", "Bob", "Charlie", "Diana", "Eve",
                         "Frank", "Grace", "Henry", "Ivy", "Jack"]
            name = bot_names[i] if i < len(bot_names) else f"Bot{i+1}"
            self.players.append(Bot(name, starting_chips))

        self.human = self.players[0]
        self.dealer_idx = 0
        self.community_cards: List[Card] = []

        # 下注状态
        self.pot = 0
        self.current_bet = 0
        self.last_raiser = None
        self.min_raise = 0
        self.actions_this_round = []

        # 当前行动玩家
        self.current_player_idx = 0
        self.waiting_for_human = False
        self.human_action_ready = False

        # 日志和统计
        self.messages = []
        self.hand_num = 0
        self.showdown_hands = []

        # 盲注额
        self.big_blind = max(10, self.starting_chips // 100)
        self.small_blind = self.big_blind // 2

    # ---- 辅助方法 ----

    def _playing(self) -> List[int]:
        """有筹码的玩家索引"""
        return [i for i, p in enumerate(self.players) if p.is_playing]

    def _active(self) -> List[int]:
        """未弃牌且未全下的玩家索引"""
        return [i for i, p in enumerate(self.players) if p.is_playing and not p.folded and not p.all_in]

    def _in_hand(self) -> List[int]:
        """还在本局中（未弃牌）的玩家索引"""
        return [i for i, p in enumerate(self.players) if p.is_playing and not p.folded]

    def add_message(self, msg: str):
        self.messages.append(msg)
        if len(self.messages) > 100:
            self.messages = self.messages[-50:]

    # ---- 新一局 ----

    def start_new_hand(self):
        """开始新一局"""
        self.hand_num += 1
        self.community_cards = []
        self.pot = 0
        self.current_bet = 0
        self.last_raiser = None
        self.min_raise = self.big_blind
        self.actions_this_round = []
        self.showdown_hands = []
        self.human_action_ready = False
        self.waiting_for_human = False

        playing = self._playing()
        if len(playing) < 2:
            self.add_message("游戏结束！")
            self.phase = GamePhase.WAITING
            return

        for p in self.players:
            p.reset_round()

        self.deck = Deck()
        self._advance_dealer()

        # 发牌
        for _ in range(2):
            for idx in playing:
                self.players[idx].hand.append(self.deck.deal())

        # 下盲注
        self._post_blinds()

        self.phase = GamePhase.PREFLOP
        self.add_message(f"--- 第 {self.hand_num} 手 [{self.small_blind}/{self.big_blind}] ---")
        self.add_message(f"庄位: {self.players[self.dealer_idx].name}")

        # 设置翻牌前起始玩家（大盲左首）
        self._set_preflop_first()
        self._start_round()

    def _advance_dealer(self):
        """推进庄位到下一个有筹码的玩家"""
        playing = self._playing()
        if not playing:
            return
        if self.dealer_idx in playing:
            pos = playing.index(self.dealer_idx)
            self.dealer_idx = playing[(pos + 1) % len(playing)]
        else:
            self.dealer_idx = playing[0]

    def _post_blinds(self):
        """下大小盲注"""
        playing = self._playing()
        if len(playing) < 2:
            return

        dealer_idx_in_playing = playing.index(self.dealer_idx)
        sb_idx = playing[(dealer_idx_in_playing + 1) % len(playing)]
        bb_idx = playing[(dealer_idx_in_playing + 2) % len(playing)]

        sb_player = self.players[sb_idx]
        bb_player = self.players[bb_idx]

        sb_amt = sb_player.place_bet(self.small_blind)
        self.pot += sb_amt
        self.add_message(f"{sb_player.name} 小盲 {sb_amt}")

        bb_amt = bb_player.place_bet(self.big_blind)
        self.pot += bb_amt
        self.add_message(f"{bb_player.name} 大盲 {bb_amt}")

        self.current_bet = bb_amt
        self.min_raise = self.big_blind
        self.last_raiser = bb_player.name

    def _set_preflop_first(self):
        """翻牌前：从大盲左首开始"""
        playing = self._playing()
        if len(playing) < 3:
            # 只有2个人时，小盲（dealer）先行动
            # 但实际上heads-up：dealer=小盲，先行动
            if len(playing) == 2:
                dealer_pos = playing.index(self.dealer_idx)
                # HU: dealer是SB, dealer+1是BB, dealer先行动（翻牌前）
                self.current_player_idx = playing[dealer_pos]
                return
            self.current_player_idx = playing[0]
            return

        dealer_pos = playing.index(self.dealer_idx)
        # 大盲 = dealer + 2
        bb_pos = (dealer_pos + 2) % len(playing)
        # 大盲左首 = dealer + 3
        start_pos = (bb_pos + 1) % len(playing)
        self.current_player_idx = playing[start_pos]

    def _set_postflop_first(self):
        """翻牌后：从庄左首第一个未弃牌玩家开始"""
        in_hand = self._in_hand()
        if not in_hand:
            return

        if self.dealer_idx in in_hand:
            dealer_pos = in_hand.index(self.dealer_idx)
        else:
            dealer_pos = len(in_hand) - 1

        for offset in range(1, len(in_hand) + 1):
            idx = in_hand[(dealer_pos + offset) % len(in_hand)]
            if not self.players[idx].folded and not self.players[idx].all_in:
                self.current_player_idx = idx
                return
        self.current_player_idx = in_hand[0]

    def _start_round(self):
        """开始一个新的下注轮"""
        self.actions_this_round = []
        self.waiting_for_human = False
        self.human_action_ready = False

        active = self._active()
        if len(active) <= 1:
            self._advance_phase()
            return

        self._process_turns()

    def _start_new_betting_round(self):
        """翻牌后：重置下注并开始"""
        self.current_bet = 0
        self.last_raiser = None
        self.min_raise = self.big_blind
        self.actions_this_round = []
        self.waiting_for_human = False
        self.human_action_ready = False

        self._set_postflop_first()

        active = self._active()
        if len(active) <= 1:
            self._advance_phase()
            return

        self._process_turns()

    def _process_turns(self):
        """处理所有Bot回合（迭代，非递归）"""
        while True:
            if self.phase in (GamePhase.ROUND_OVER, GamePhase.SHOWDOWN, GamePhase.WAITING):
                return

            # 检查下注轮是否结束
            if self._round_complete():
                self._advance_phase()
                return

            player = self.players[self.current_player_idx]

            # 跳过已弃牌/全下的玩家
            if player.folded or player.all_in or not player.is_playing:
                self._goto_next()
                continue

            if player.is_bot:
                self.waiting_for_human = False
                gs = self._build_game_state()
                action, amount = player.decide(gs)
                self._do_action(player, action, amount)
                self._goto_next()
            else:
                self.waiting_for_human = True
                self.human_action_ready = False
                return

    def _goto_next(self):
        """前进到下一个需要行动的玩家"""
        in_hand = self._in_hand()
        if len(in_hand) <= 1:
            self._end_hand()
            return

        if self.current_player_idx not in in_hand:
            self.current_player_idx = in_hand[0]
            return

        pos = in_hand.index(self.current_player_idx)
        for _ in range(1, len(in_hand)):
            n = (pos + 1) % len(in_hand)
            idx = in_hand[n]
            if not self.players[idx].folded and not self.players[idx].all_in:
                self.current_player_idx = idx
                return
            pos = n

        # 所有剩余玩家都全下了
        if self._round_complete():
            self._advance_phase()

    def _round_complete(self) -> bool:
        """检查当前下注轮是否结束"""
        active = self._active()
        if len(active) <= 1:
            return True

        # 没有行动记录
        if not self.actions_this_round:
            return False

        # 检查活跃玩家是否都匹配了下注
        for idx in active:
            p = self.players[idx]
            if p.hand_bet < self.current_bet:
                return False

        return True

    def _advance_phase(self):
        """推进到下一阶段"""
        if self.phase == GamePhase.PREFLOP:
            self._deal_community(3)
            self.phase = GamePhase.FLOP
            self.add_message("--- 翻牌 ---")
            self.add_message(self.get_community_str())
            self._start_new_betting_round()
        elif self.phase == GamePhase.FLOP:
            self._deal_community(1)
            self.phase = GamePhase.TURN
            self.add_message("--- 转牌 ---")
            self.add_message(self.get_community_str())
            self._start_new_betting_round()
        elif self.phase == GamePhase.TURN:
            self._deal_community(1)
            self.phase = GamePhase.RIVER
            self.add_message("--- 河牌 ---")
            self.add_message(self.get_community_str())
            self._start_new_betting_round()
        elif self.phase == GamePhase.RIVER:
            self._showdown()

    def _deal_community(self, n: int):
        for _ in range(n):
            self.community_cards.append(self.deck.deal())

    def _end_hand(self):
        """提前结束本局（所有人弃牌只剩一人）"""
        in_hand = self._in_hand()
        if len(in_hand) == 1:
            winner = self.players[in_hand[0]]
            winner.add_chips(self.pot)
            self.add_message(f"{winner.name} 赢得 {self.pot} 筹码（其他人全部弃牌）")
            self.pot = 0
        self.phase = GamePhase.ROUND_OVER

    # ---- 人类玩家的行动 ----

    def execute_human_action(self, action: str, amount: int = 0):
        """执行人类玩家的行动"""
        if not self.waiting_for_human or self.human_action_ready:
            return

        player = self.human
        to_call = self.current_bet - player.hand_bet

        if action == 'fold':
            self._do_action(player, 'fold', 0)
            self.human_action_ready = True
            self.waiting_for_human = False
            self._goto_next()
            self._continue_or_advance()
            return

        elif action == 'check':
            if to_call > 0:  # 不能过牌
                return
            self._do_action(player, 'check', 0)
            self.human_action_ready = True
            self.waiting_for_human = False
            self._goto_next()
            self._continue_or_advance()
            return

        elif action == 'call':
            if to_call <= 0:  # 不需要跟注
                return
            actual = min(to_call, player.chips)
            self._do_action(player, 'call', actual)
            self.human_action_ready = True
            self.waiting_for_human = False
            self._goto_next()
            self._continue_or_advance()
            return

        elif action == 'bet':
            if to_call > 0:  # 有人下注了，改为raise
                action = 'raise'
            else:
                amt = max(amount, self.big_blind)
                amt = min(amt, player.chips)
                self._do_action(player, 'bet', amt)
                self.human_action_ready = True
                self.waiting_for_human = False
                self._goto_next()
                self._continue_or_advance()
                return

        if action == 'raise':
            min_raise_amt = self.current_bet + max(self.min_raise, to_call if to_call > self.min_raise else self.min_raise)
            # 玩家可支配总额
            max_total = player.chips + player.hand_bet
            amt = max(amount, min_raise_amt)
            if amt > max_total:
                amt = max_total
            if amt <= player.hand_bet + to_call:
                # 不够最小加注，视为跟注或全下
                if player.chips > to_call:
                    return
                amt = max_total
            self._do_action(player, 'raise', amt)
            self.human_action_ready = True
            self.waiting_for_human = False
            self._goto_next()
            self._continue_or_advance()
            return

        elif action == 'all_in':
            if player.chips <= 0:
                return
            self._do_action(player, 'all_in', player.chips)
            self.human_action_ready = True
            self.waiting_for_human = False
            self._goto_next()
            self._continue_or_advance()
            return

    def _continue_or_advance(self):
        """行动后继续流程或推进阶段"""
        if self.phase in (GamePhase.ROUND_OVER, GamePhase.SHOWDOWN):
            return
        if self._round_complete():
            self._advance_phase()
        else:
            self._process_turns()

    # ---- 行动执行 ----

    def _do_action(self, player: Player, action: str, amount: int):
        """执行行动"""
        self.actions_this_round.append((player.name, action, amount))

        if action == 'fold':
            player.folded = True
            player.last_action = "弃牌"
            self.add_message(f"{player.name} 弃牌")
            self._check_early_win()

        elif action == 'check':
            player.last_action = "过牌"
            self.add_message(f"{player.name} 过牌")

        elif action == 'call':
            old_bet = player.hand_bet
            actual = player.place_bet(amount)
            self.pot += actual
            player.last_action = f"跟注 {actual}"
            self.add_message(f"{player.name} 跟注 {actual}")

        elif action == 'bet':
            old_bet = player.hand_bet
            actual = player.place_bet(amount)
            self.pot += actual
            self.current_bet = player.hand_bet
            self.last_raiser = player.name
            self.min_raise = max(self.big_blind, actual)
            player.last_action = f"下注 {actual}"
            self.add_message(f"{player.name} 下注 {actual}")

        elif action == 'raise':
            old_total = player.hand_bet
            target_total = min(amount, player.chips + old_total)
            additional = target_total - old_total
            if additional <= 0:
                return  # 无效加注
            actual = player.place_bet(additional)
            self.pot += actual

            new_total = player.hand_bet
            to_call = self.current_bet - old_total

            # 实际加注增量 = 新总额 - 当前下注额
            raise_increment = new_total - self.current_bet
            if raise_increment > 0:
                self.min_raise = max(self.min_raise, raise_increment)
            self.current_bet = new_total
            self.last_raiser = player.name
            player.last_action = f"加注到 {new_total}"
            self.add_message(f"{player.name} 加注到 {new_total}")

        elif action == 'all_in':
            old_total = player.hand_bet
            actual = player.place_bet(player.chips)
            self.pot += actual
            new_total = player.hand_bet

            if new_total > self.current_bet:
                raise_increment = new_total - self.current_bet
                if raise_increment > 0:
                    self.min_raise = max(self.min_raise, raise_increment)
                self.current_bet = new_total
                self.last_raiser = player.name
                player.last_action = f"全下 {new_total}"
                self.add_message(f"{player.name} 全下 {new_total}")
            elif new_total == self.current_bet:
                player.last_action = f"全下跟注 {new_total}"
                self.add_message(f"{player.name} 全下 {new_total}（跟注）")
            else:
                player.last_action = f"全下 {new_total}"
                self.add_message(f"{player.name} 全下 {new_total}")

    def _check_early_win(self):
        in_hand = self._in_hand()
        active = self._active()
        if len(in_hand) <= 1:
            self._end_hand()

    # ---- 摊牌 ----

    def _showdown(self):
        self.phase = GamePhase.SHOWDOWN
        in_hand = self._in_hand()

        if len(in_hand) <= 1:
            if in_hand:
                self.players[in_hand[0]].add_chips(self.pot)
                self.add_message(f"{self.players[in_hand[0]].name} 赢得 {self.pot} 筹码")
            self.pot = 0
            self.phase = GamePhase.ROUND_OVER
            return

        self.add_message("=== 摊牌 ===")

        results = []
        for idx in in_hand:
            p = self.players[idx]
            score, best_cards = best_hand_with_cards(p.hand, self.community_cards)
            results.append((p, score, best_cards))
            self.showdown_hands.append((p, score, best_cards))
            cstr = " ".join(str(c) for c in best_cards)
            self.add_message(f"  {p.name}: {hand_name(score)} ({cstr})")

        self._distribute_pot(results)
        self.phase = GamePhase.ROUND_OVER

    def _distribute_pot(self, results):
        """分配底池（含边池）"""
        # 所有未弃牌玩家（含全下的）
        all_players = []
        for p in self.players:
            if p.is_playing and not p.folded:
                all_players.append(p)
            elif p.all_in and not p.folded:
                all_players.append(p)

        # 全下玩家（按金额排序）
        all_in_list = [(p, p.hand_bet) for p in all_players if p.all_in]
        all_in_list.sort(key=lambda x: x[1])

        pots = []
        prev = 0

        for _, bet in all_in_list:
            if bet <= prev:
                continue
            diff = bet - prev
            total = 0
            for p in all_players:
                total += min(diff, max(0, p.hand_bet - prev))
            if total > 0:
                eligible = [r for r in results if r[0].hand_bet >= bet]
                pots.append((total, eligible))
            prev = bet

        # 剩余
        if all_players:
            total_remaining = sum(p.hand_bet for p in all_players)
            remainder = total_remaining - prev * len(all_players)
            if remainder > 0 or not pots:
                if not pots:
                    remainder = total_remaining
                eligible = [r for r in results if not r[0].all_in] or results
                pots.append((remainder, eligible))

        # 无全下
        if not pots:
            total = sum(p.hand_bet for p in all_players)
            if total > 0:
                pots = [(total, results)]

        for pot_amount, eligible in pots:
            if not eligible or pot_amount <= 0:
                continue
            eligible.sort(key=lambda r: r[1], reverse=True)
            best = eligible[0][1]
            winners = [r for r in eligible if compare_hands(r[1], best) == 0]

            share = pot_amount // len(winners)
            rem = pot_amount % len(winners)
            for i, w in enumerate(winners):
                w[0].add_chips(share + (1 if i < rem else 0))

            if len(winners) == 1:
                self.add_message(f"{winners[0][0].name} 赢得 {pot_amount} 筹码 ({hand_name(best)})")
            else:
                ns = " ".join(w[0].name for w in winners)
                self.add_message(f"平局！{ns} 各赢得 {share} 筹码")

    # ---- 查询方法 ----

    def get_winner(self):
        winner = max(self.players, key=lambda p: p.chips)
        return winner if winner.chips > 0 else None

    def get_community_str(self) -> str:
        return " ".join(str(c) for c in self.community_cards) if self.community_cards else ""

    def _build_game_state(self) -> dict:
        active_players = [p for p in self.players if p.is_playing and not p.folded]
        current_player = self.players[self.current_player_idx]
        positions = dict(enumerate([p.name for p in active_players]))
        # reverse lookup
        pos_map = {p.name: i for i, p in enumerate(active_players)}
        return {
            'phase': self.phase,
            'pot': self.pot,
            'current_bet': self.current_bet,
            'player_bets': {p.name: p.hand_bet for p in self.players},
            'last_raiser': self.last_raiser,
            'min_raise': self.min_raise,
            'community_cards': self.community_cards,
            'positions': pos_map,
            'num_active': len(active_players),
            'big_blind': self.big_blind,
            'player_chips': current_player.chips,
        }

    def get_human_actions(self) -> List[Tuple[str, str, int]]:
        if not self.waiting_for_human:
            return []

        player = self.human
        actions = []
        to_call = self.current_bet - player.hand_bet

        if to_call <= 0:
            actions.append(('check', '过牌', 0))
            if player.chips >= self.big_blind:
                actions.append(('bet', f'下注 {self.big_blind}', self.big_blind))
        else:
            actions.append(('fold', '弃牌', 0))
            call_amt = min(to_call, player.chips)
            actions.append(('call', f'跟注 {call_amt}', call_amt))
            if player.chips > to_call:
                min_raise_amt = self.current_bet + max(self.min_raise, call_amt)
                if min_raise_amt <= player.chips + player.hand_bet:
                    actions.append(('raise', '加注', min_raise_amt))
            actions.append(('all_in', '全下', player.chips))

        return actions

    @property
    def num_active_players(self) -> int:
        return len(self._in_hand())