# cards.py - 扑克牌核心类
import random
from enum import IntEnum

SUIT_SYMBOLS = {0: '♠', 1: '♣', 2: '♥', 3: '♦'}
SUIT_NAMES = {0: 'spades', 1: 'clubs', 2: 'hearts', 3: 'diamonds'}
RANK_NAMES = {2: '2', 3: '3', 4: '4', 5: '5', 6: '6', 7: '7', 8: '8',
              9: '9', 10: '10', 11: 'J', 12: 'Q', 13: 'K', 14: 'A'}


class Suit(IntEnum):
    SPADES = 0
    CLUBS = 1
    HEARTS = 2
    DIAMONDS = 3

    def __str__(self):
        return SUIT_SYMBOLS[self.value]

    def __repr__(self):
        return SUIT_NAMES[self.value]


class Card:
    """一张扑克牌"""

    def __init__(self, suit: Suit, rank: int):
        self.suit = Suit(suit)
        self.rank = rank  # 2-14, 14=A

    def __str__(self):
        return f"{RANK_NAMES[self.rank]}{self.suit}"

    def __repr__(self):
        return f"Card({self.suit}, {self.rank})"

    def __eq__(self, other):
        if isinstance(other, Card):
            return self.rank == other.rank and self.suit == other.suit
        return NotImplemented

    def __hash__(self):
        return hash((self.suit, self.rank))

    @property
    def rank_name(self) -> str:
        return RANK_NAMES[self.rank]

    @property
    def suit_name(self) -> str:
        return SUIT_NAMES[self.suit]


class Deck:
    """一副52张的牌堆"""

    def __init__(self):
        self.cards = []
        self.reset()

    def reset(self):
        """重置为全新的52张牌"""
        self.cards = [Card(suit, rank)
                      for suit in Suit
                      for rank in range(2, 15)]
        self.shuffle()

    def shuffle(self):
        """洗牌"""
        random.shuffle(self.cards)

    def deal(self) -> Card:
        """发一张牌"""
        if not self.cards:
            raise RuntimeError("牌堆已空！")
        return self.cards.pop()

    def __len__(self):
        return len(self.cards)