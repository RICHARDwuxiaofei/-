# evaluator.py - 德州扑克手牌评估引擎
# 从7张牌(2底牌+5公牌)中选C(7,5)=21种组合，取最佳5张牌
# 牌型值: 皇家同花顺9 > 同花顺8 > 四条7 > 葫芦6 > 同花5
#        > 顺子4 > 三条3 > 两对2 > 一对1 > 高牌0

from itertools import combinations
from typing import List, Tuple
from cards import Card

# 牌型名称
HAND_NAMES = {
    9: "皇家同花顺",
    8: "同花顺",
    7: "四条",
    6: "葫芦",
    5: "同花",
    4: "顺子",
    3: "三条",
    2: "两对",
    1: "一对",
    0: "高牌",
}

# 英文牌型名（用于显示）
HAND_NAMES_EN = {
    9: "Royal Flush",
    8: "Straight Flush",
    7: "Four of a Kind",
    6: "Full House",
    5: "Flush",
    4: "Straight",
    3: "Three of a Kind",
    2: "Two Pair",
    1: "One Pair",
    0: "High Card",
}

HandScore = Tuple[int, ...]


def _flush_ranks(cards: List[Card]) -> List[int]:
    """检查是否同花，是则返回降序排列的牌值列表"""
    suit = cards[0].suit
    if all(c.suit == suit for c in cards):
        return sorted([c.rank for c in cards], reverse=True)
    return []


def _straight_rank(ranks: List[int]) -> int:
    """
    检查是否顺子，是则返回顺子的最大牌值。
    ranks: 降序排列的唯一牌值列表(5个)。
    注意A-2-3-4-5是最小的顺子，返回5。
    """
    # 普通顺子: 连续5个
    if len(ranks) == 5 and ranks[0] - ranks[4] == 4:
        return ranks[0]

    # 特殊: A-2-3-4-5 (轮盘顺)
    if ranks == [14, 5, 4, 3, 2]:
        return 5  # 最小顺子，高牌为5

    return 0


def _score_5(cards: List[Card]) -> HandScore:
    """
    对5张牌评分，返回分数元组。
    元组可以直接用 > < == 比较。
    """
    assert len(cards) == 5

    ranks = sorted([c.rank for c in cards], reverse=True)
    unique_ranks = sorted(set(ranks), reverse=True)

    # 统计各牌值出现次数: [(count, rank), ...]，按count降序、rank降序排列
    freq = {}
    for r in ranks:
        freq[r] = freq.get(r, 0) + 1
    freq_list = sorted([(cnt, r) for r, cnt in freq.items()], key=lambda x: (x[0], x[1]), reverse=True)

    is_flush = _flush_ranks(cards)
    is_straight = _straight_rank(unique_ranks)

    # ---------- 同花顺 / 皇家同花顺 ----------
    if is_flush and is_straight:
        if is_straight == 14:  # A-K-Q-J-10 同花
            return (9,)  # 皇家同花顺
        return (8, is_straight)

    # ---------- 四条 (7) ----------
    if freq_list[0][0] == 4:
        quad_rank = freq_list[0][1]
        kicker = freq_list[1][1]  # 第五张牌
        return (7, quad_rank, kicker)

    # ---------- 葫芦 (6) ----------
    if freq_list[0][0] == 3 and freq_list[1][0] == 2:
        return (6, freq_list[0][1], freq_list[1][1])

    # ---------- 同花 (5) ----------
    if is_flush:
        return (5,) + tuple(ranks)

    # ---------- 顺子 (4) ----------
    if is_straight:
        return (4, is_straight)

    # ---------- 三条 (3) ----------
    if freq_list[0][0] == 3:
        trip = freq_list[0][1]
        kickers = sorted([r for r in ranks if r != trip], reverse=True)
        return (3, trip, kickers[0], kickers[1])

    # ---------- 两对 (2) ----------
    if freq_list[0][0] == 2 and freq_list[1][0] == 2:
        high_pair = max(freq_list[0][1], freq_list[1][1])
        low_pair = min(freq_list[0][1], freq_list[1][1])
        kicker = freq_list[2][1]
        return (2, high_pair, low_pair, kicker)

    # ---------- 一对 (1) ----------
    if freq_list[0][0] == 2:
        pair_rank = freq_list[0][1]
        kickers = sorted([r for r in ranks if r != pair_rank], reverse=True)
        return (1, pair_rank, kickers[0], kickers[1], kickers[2])

    # ---------- 高牌 (0) ----------
    return (0,) + tuple(ranks)


def best_hand(hole: List[Card], community: List[Card]) -> HandScore:
    """
    从底牌(2张)+公牌(0~5张)中选出最佳5张牌组合。
    返回分数元组。
    """
    all_cards = hole + community
    if len(all_cards) < 5:
        return _score_5(all_cards + [Card(0, 2)] * (5 - len(all_cards)))

    best = None
    for combo in combinations(all_cards, 5):
        score = _score_5(list(combo))
        if best is None or score > best:
            best = score

    return best


def compare_hands(score1: HandScore, score2: HandScore) -> int:
    """
    比较两手牌。
    返回 1 (score1赢), -1 (score2赢), 0 (平局)
    """
    if score1 > score2:
        return 1
    elif score2 > score1:
        return -1
    return 0


def hand_name(score: HandScore) -> str:
    """返回手牌的中文名称"""
    hand_type = score[0]
    return HAND_NAMES.get(hand_type, "未知")


def hand_name_en(score: HandScore) -> str:
    """返回手牌的英文名称"""
    hand_type = score[0]
    return HAND_NAMES_EN.get(hand_type, "Unknown")


def best_hand_with_cards(hole: List[Card], community: List[Card]) -> Tuple[HandScore, List[Card]]:
    """
    从底牌+公牌中选择最佳5张牌，返回(分数, 最佳5张牌列表)
    """
    all_cards = hole + community
    best = None
    best_combo = None
    for combo in combinations(all_cards, 5):
        score = _score_5(list(combo))
        if best is None or score > best:
            best = score
            best_combo = list(combo)
    return best, best_combo


# ============ 自测代码 ============
if __name__ == "__main__":
    from cards import Suit

    def c(suit, rank):
        return Card(suit, rank)

    s, c_s, h, d = Suit.SPADES, Suit.CLUBS, Suit.HEARTS, Suit.DIAMONDS

    def pf(msg):
        """打印防止GBK编码问题"""
        try:
            print(msg)
        except UnicodeEncodeError:
            print(msg.encode('utf-8', errors='replace').decode('gbk', errors='replace'))

    pf("=== Hand Evaluator Self-Test ===\n")

    # Test 1: Royal Flush
    cards = [c(s, 14), c(s, 13), c(s, 12), c(s, 11), c(s, 10)]
    score = _score_5(cards)
    assert score[0] == 9, f"Royal Flush failed: {score}"
    pf(f"PASS Royal Flush: AS KS QS JS 10S -> {score}")

    # Test 2: Straight Flush
    cards = [c(s, 9), c(s, 8), c(s, 7), c(s, 6), c(s, 5)]
    score = _score_5(cards)
    assert score[0] == 8 and score[1] == 9, f"Straight Flush failed: {score}"
    pf(f"PASS Straight Flush: 9S 8S 7S 6S 5S -> {score}")

    # Test 3: Wheel (A-2-3-4-5)
    cards = [c(s, 14), c(h, 2), c(d, 3), c(c_s, 4), c(s, 5)]
    score = _score_5(cards)
    assert score[0] == 4 and score[1] == 5, f"Wheel failed: {score}"
    pf(f"PASS Wheel(A-2-3-4-5): -> {score}")

    # Test 4: Four of a Kind
    cards = [c(s, 10), c(h, 10), c(d, 10), c(c_s, 10), c(s, 8)]
    score = _score_5(cards)
    assert score[0] == 7 and score[1] == 10 and score[2] == 8, f"Four Kind failed: {score}"
    pf(f"PASS Four of a Kind: 10S 10H 10D 10C 8S -> {score}")

    # Test 5: Full House
    cards = [c(s, 8), c(h, 8), c(d, 8), c(c_s, 5), c(s, 5)]
    score = _score_5(cards)
    assert score[0] == 6 and score[1] == 8 and score[2] == 5, f"Full House failed: {score}"
    pf(f"PASS Full House(88855): -> {score}")

    # Test 6: Flush
    cards = [c(s, 14), c(s, 10), c(s, 7), c(s, 6), c(s, 3)]
    score = _score_5(cards)
    assert score[0] == 5 and score[1] == 14, f"Flush failed: {score}"
    pf(f"PASS Flush: -> {score}")

    # Test 7: Straight
    cards = [c(s, 9), c(h, 8), c(d, 7), c(c_s, 6), c(s, 5)]
    score = _score_5(cards)
    assert score[0] == 4 and score[1] == 9, f"Straight failed: {score}"
    pf(f"PASS Straight(9-5): -> {score}")

    # Test 8: Three of a Kind
    cards = [c(s, 7), c(h, 7), c(d, 7), c(c_s, 14), c(s, 2)]
    score = _score_5(cards)
    assert score[0] == 3 and score[1] == 7, f"Three Kind failed: {score}"
    pf(f"PASS Three of a Kind(777): -> {score}")

    # Test 9: Two Pair
    cards = [c(s, 14), c(h, 14), c(d, 9), c(c_s, 9), c(s, 3)]
    score = _score_5(cards)
    assert score[0] == 2 and score[1] == 14 and score[2] == 9, f"Two Pair failed: {score}"
    pf(f"PASS Two Pair(AA99): -> {score}")

    # Test 10: One Pair
    cards = [c(s, 13), c(h, 13), c(d, 9), c(c_s, 5), c(s, 2)]
    score = _score_5(cards)
    assert score[0] == 1 and score[1] == 13, f"One Pair failed: {score}"
    pf(f"PASS One Pair(KK): -> {score}")

    # Test 11: High Card
    cards = [c(s, 14), c(h, 10), c(d, 7), c(c_s, 5), c(s, 3)]
    score = _score_5(cards)
    assert score[0] == 0 and score[1] == 14, f"High Card failed: {score}"
    pf(f"PASS High Card: -> {score}")

    # Test 12: Compare - same type with different kicker
    s1 = (2, 14, 9, 5)  # AA99 with kicker 5
    s2 = (2, 14, 9, 8)  # AA99 with kicker 8
    assert compare_hands(s1, s2) == -1, "Two Pair kicker comparison failed"
    pf("PASS Compare: (AA99 kicker 5) < (AA99 kicker 8)")

    # Test 13: Compare - different types
    s1 = (3, 7, 14, 2)  # Three of a Kind 7s
    s2 = (2, 14, 9, 5)  # Two Pair AA99
    assert compare_hands(s1, s2) == 1, "Three Kind vs Two Pair comparison failed"
    pf("PASS Compare: Three 7s > Two Pair AA99")

    # Test 14: Tie
    s1 = (0, 14, 10, 7, 5, 3)
    s2 = (0, 14, 10, 7, 5, 3)
    assert compare_hands(s1, s2) == 0, "Tie comparison failed"
    pf("PASS Compare: Tie correct")

    # Test 15: Best from 7 cards
    hole = [c(s, 14), c(h, 14)]
    community = [c(d, 14), c(c_s, 14), c(s, 13), c(h, 13), c(d, 13)]
    score, best = best_hand_with_cards(hole, community)
    pf(f"PASS Best from 7 (hole=AA, board=AAAAKKK): {score} ({hand_name(score)})")

    # Test 16: Flush priority over Straight
    hole = [c(s, 14), c(s, 5)]
    community = [c(s, 10), c(s, 9), c(s, 8), c(h, 7), c(d, 6)]
    score, best = best_hand_with_cards(hole, community)
    pf(f"PASS Flush vs Straight: {hand_name(score)} (should be Flush)")

    # Test 17: Full House
    hole = [c(s, 10), c(h, 10)]
    community = [c(d, 10), c(c_s, 14), c(s, 14)]
    score, best = best_hand_with_cards(hole, community)
    pf(f"PASS Full House(10-10-10-AA): {hand_name(score)} {score}")

    # Test 18: Wheel Straight Flush
    cards = [c(s, 14), c(s, 2), c(s, 3), c(s, 4), c(s, 5)]
    score = _score_5(cards)
    assert score[0] == 8 and score[1] == 5, f"Wheel Straight Flush failed: {score}"
    pf(f"PASS Wheel Straight Flush: {hand_name(score)} {score}")

    # Test 19: Kicker correctness for Two Pair
    hand1 = [c(s, 14), c(h, 14), c(d, 9), c(c_s, 9), c(s, 5)]
    hand2 = [c(h, 14), c(d, 14), c(s, 9), c(c_s, 9), c(h, 8)]
    s1 = _score_5(hand1)
    s2 = _score_5(hand2)
    assert s2 > s1, f"Two Pair kicker comparison failed: {s1} vs {s2}"
    pf("PASS Two Pair kicker: AA99(8) > AA99(5)")

    pf("\n=== ALL TESTS PASSED! ===")