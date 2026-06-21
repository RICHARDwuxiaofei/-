# main.py - 德州扑克游戏入口
import sys
import os

# 确保能找到模块
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from ui import run_game

if __name__ == "__main__":
    run_game()