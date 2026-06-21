# player.py - 玩家类和Bot策略
from typing import List, Optional, Tuple
from cards import Card, RANK_NAMES
from evaluator import best_hand, HandScore


class Player:
    """玩家基类"""

    def __init__(self, name: str, chips: int = 1000, is_bot: bool = False):
        self.name = name
        self.chips = chips
        self.is_bot = is_bot
        self.hand: List[Card] = []       # 2张底牌
        self.folded = False
        self.all_in = False
        self.hand_bet = 0                # 本局总下注（用于底池分配，不清零）
        self.last_action = ""            # 最近行动描述
        self.seat_index = 0

    def reset_round(self):
        """新一局重置"""
        self.hand = []
        self.folded = False
        self.all_in = False
        self.hand_bet = 0
        self.last_action = ""

    def place_bet(self, amount: int) -> int:
        """下注，返回实际下注额（不能超过chips）"""
        actual = min(amount, self.chips)
        self.chips -= actual
        self.hand_bet += actual
        if self.chips == 0:
            self.all_in = True
        return actual

    def add_chips(self, amount: int):
        """赢得筹码"""
        self.chips += amount

    @property
    def is_active(self) -> bool:
        """还在局中（未弃牌、未全下）"""
        return not self.folded and not self.all_in

    @property
    def is_playing(self) -> bool:
        """还在游戏中（有筹码）"""
        return self.chips > 0

    def __str__(self):
        return f"{self.name}({self.chips})"


class Bot(Player):
    """Bot玩家 - 带AI策略"""

    def __init__(self, name: str, chips: int = 1000):
        super().__init__(name, chips, is_bot=True)

    def decide(self, game_state: dict) -> Tuple[str, int]:
        """
        Bot决策。
        返回: ('fold'|'check'|'call'|'bet'|'raise', amount)
        """
        from game import GamePhase

        phase = game_state['phase']
        current_bet = game_state['current_bet']
        my_bet = game_state['player_bets'].get(self.name, 0)
        to_call = current_bet - my_bet
        pot = game_state['pot']
        is_raiser = game_state['last_raiser'] == self.name

        # 如果是小盲/大盲且无人加注，直接过
        if to_call == 0 and not is_raiser:
            return self._decide_no_bet(phase, game_state)

        # 需要跟注或加注
        return self._decide_bet_action(to_call, pot, phase, game_state)

    def _hand_strength_preflop(self) -> int:
        """翻牌前手牌强度 (1-5)"""
        if len(self.hand) < 2:
            return 1
        c1, c2 = self.hand[0], self.hand[1]
        r1, r2 = max(c1.rank, c2.rank), min(c1.rank, c2.rank)
        suited = c1.suit == c2.suit
        gap = r1 - r2

        # 底牌强度判断
        is_premium = (r1 == 14 and r2 >= 13) or (r1 == 13 and r2 == 14)
        is_strong = (r1 == 14 and r2 >= 12) or (r1 == 13 and r2 >= 13) or (r1 == 12 and r2 == 12)
        is_medium = (r1 >= 10 and r2 >= 10) or (r1 == 14 and r2 >= 11) or \
                    (r1 == 13 and r2 >= 11 and suited)
        is_speculative = (r1 >= 8 and r2 >= 8) or \
                         (gap <= 2 and suited and r1 >= 10) or \
                         (r1 == 14 and r2 >= 9) or \
                         (gap <= 1 and r1 >= 11)

        pocket_pair = (r1 == r2)
        high_cards = r1 + r2

        if pocket_pair and r1 >= 10:
            if r1 >= 14: return 5
            if r1 >= 12: return 4
            return 3

        if suited and r1 >= 13 and r2 >= 13:
            return 5
        if r1 >= 14 and r2 >= 13:
            return 4
        if r1 >= 14 and r2 >= 12:
            if suited: return 4
            return 3
        if r1 >= 12 and r2 >= 12:
            return 3
        if suited and r1 >= 13 and r2 >= 11:
            return 3
        if high_cards >= 22:
            return 2
        if suited and gap <= 2:
            return 2

        return 1

    def _made_hand_rank(self, game_state: dict) -> int:
        """评估当前成手强度: 0=高牌 ... 9=皇家同花顺"""
        score = best_hand(self.hand, game_state['community_cards'])
        return score[0] if score else 0

    def _decide_no_bet(self, phase, game_state) -> Tuple[str, int]:
        """无人下注时的决策"""
        from game import GamePhase

        if phase == GamePhase.PREFLOP:
            strength = self._hand_strength_preflop()
            pos = game_state['positions'].get(self.name, 0)
            num_active = game_state['num_active']

            # 根据位置调整
            if pos < num_active / 3:  # 前位
                if strength >= 4:
                    return ('bet', self._bet_size(game_state, 0.8))
                elif strength >= 3:
                    return ('check', 0)
                else:
                    return ('check', 0)
            elif pos < num_active * 2 / 3:  # 中位
                if strength >= 4:
                    return ('bet', self._bet_size(game_state, 0.7))
                elif strength >= 3:
                    return ('check', 0)
                else:
                    return ('check', 0)
            else:  # 后位
                if strength >= 3:
                    return ('bet', self._bet_size(game_state, 0.7))
                elif strength >= 2 and game_state['pot'] > 0:
                    # 偶尔偷盲
                    if game_state['pot'] < 4 * game_state.get('big_blind', 10):
                        return ('bet', self._bet_size(game_state, 0.6))
                    return ('check', 0)
                else:
                    return ('check', 0)

        # 翻牌后
        hand_rank = self._made_hand_rank(game_state)
        if hand_rank >= 6:  # 葫芦+
            return ('bet', self._bet_size(game_state, 0.8))
        elif hand_rank >= 4:  # 顺子+
            return ('bet', self._bet_size(game_state, 0.6))
        elif hand_rank >= 2:  # 两对+
            return ('bet', self._bet_size(game_state, 0.5))
        elif hand_rank >= 1:  # 一对
            return ('bet', self._bet_size(game_state, 0.4))
        else:  # 高牌
            # 偶尔诈唬
            if game_state['pot'] > 20 and self.chips > game_state['pot']:
                import random
                if random.random() < 0.12:
                    return ('bet', self._bet_size(game_state, 0.6))
            return ('check', 0)

    def _decide_bet_action(self, to_call: int, pot: int, phase, game_state) -> Tuple[str, int]:
        """需要跟注或加注时的决策"""
        from game import GamePhase
        import random

        all_in_amount = self.chips
        min_raise = game_state.get('min_raise', to_call * 2)

        if phase == GamePhase.PREFLOP:
            strength = self._hand_strength_preflop()
            pot_odds = to_call / (pot + to_call) if pot + to_call > 0 else 0

            if strength >= 5:
                # Premium: 加注
                raise_size = max(min_raise, int(pot * 0.75))
                return ('raise', min(raise_size, all_in_amount))
            elif strength >= 4:
                # Strong: 跟注或加注
                if pot_odds < 0.3 and random.random() < 0.4:
                    raise_size = max(min_raise, int(pot * 0.65))
                    return ('raise', min(raise_size, all_in_amount))
                if to_call <= self.chips * 0.3:
                    return ('call', to_call)
                else:
                    return ('fold', 0)
            elif strength >= 3:
                # Medium: 便宜跟注
                if to_call <= self.chips * 0.2:
                    return ('call', to_call)
                return ('fold', 0)
            else:
                # Weak: 弃牌
                return ('fold', 0)
        else:
            # 翻牌后
            hand_rank = self._made_hand_rank(game_state)
            pot_odds = to_call / (pot + to_call) if pot + to_call > 0 else 0

            if hand_rank >= 6:  # 葫芦+
                raise_size = max(min_raise, int(pot * 0.8))
                return ('raise', min(raise_size, all_in_amount))
            elif hand_rank >= 4:  # 顺子+
                if to_call <= pot * 0.5:
                    raise_size = max(min_raise, int(pot * 0.6))
                    return ('raise', min(raise_size, all_in_amount))
                return ('call', to_call)
            elif hand_rank >= 2:  # 两对+
                if to_call <= pot * 0.5:
                    return ('call', to_call)
                elif to_call < pot * 0.75:
                    return ('call', to_call) if random.random() < 0.4 else ('fold', 0)
                return ('fold', 0)
            elif hand_rank >= 1:  # 一对
                if pot_odds < 0.25 and to_call <= self.chips * 0.2:
                    return ('call', to_call)
                return ('fold', 0)
            else:  # 高牌
                # 诈唬
                if random.random() < 0.07 and to_call <= pot * 0.3:
                    return ('call', to_call)
                return ('fold', 0)

    def _bet_size(self, game_state: dict, pot_fraction: float) -> int:
        """计算下注额"""
        pot = game_state['pot']
        my_bet = game_state['player_bets'].get(self.name, 0)
        current_bet = game_state['current_bet']

        # 如果已有下注，需要加注
        if current_bet > my_bet:
            min_raise = game_state.get('min_raise', game_state.get('big_blind', 10))
            base = current_bet + min_raise
            extra = int(pot * pot_fraction)
            return min(base + extra, self.chips)
        else:
            return min(int(pot * pot_fraction) if pot > 0 else game_state.get('big_blind', 10), self.chips)