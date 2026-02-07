import pandas as pd
import numpy as np
import logging
from typing import Dict, Any, Optional, Tuple
from dataclasses import dataclass
from enum import Enum

# 设置日志
logger = logging.getLogger(__name__)

class ExitType(Enum):
    STOP_LOSS = "硬止损(跌破入场K)"
    FAILED_B1 = "B1失败(无力/砸盘)"
    TAKE_PROFIT_HALF = "止盈一半(BBI确认)"
    TAKE_PROFIT_ALL = "全仓获利离场"
    BBI_EXIT = "跌破BBI离场"
    NONE = "继续持仓"

@dataclass
class RiskStatus:
    """记录持仓过程中的风控状态"""
    entry_price: float
    entry_low: float      # 入场那根K线的最低价
    stop_price: float     # 计算出的硬止损位
    consecutive_below_bbi: int = 0  # 连续低于BBI的天数
    consecutive_above_bbi: int = 0  # 连续站稳BBI的天数
    has_sold_half: bool = False     # 是否已经卖掉一半
    days_held: int = 0

class StockRiskManager:
    """
    针对B1策略的股票风控管理器
    核心逻辑：只输一根K线，BBI线动态止盈
    """
    
    def __init__(self, tick_size: float = 0.01, ticks_below: int = 3):
        """
        Args:
            tick_size: 最小变动单位（股票通常0.01）
            ticks_below: 止损位设在入场K线下方几个价位（2-5个）
        """
        self.tick_size = tick_size
        self.ticks_below = ticks_below

    def get_initial_stop(self, entry_low: float) -> float:
        """规则：只输一根K线，入场K最低价下方2-5个价位"""
        return entry_low - (self.ticks_below * self.tick_size)

    def evaluate_risk(self, 
                      current_data: Dict[str, Any], 
                      status: RiskStatus) -> Tuple[ExitType, str]:
        """
        每日风控检查逻辑
        current_data 包含: close, open, high, low, bbi, change_pct (当日涨幅)
        """
        c = current_data['close']
        o = current_data['open']
        l = current_data['low']
        h = current_data['high']
        bbi = current_data['bbi']
        change_pct = current_data.get('change_pct', 0)
        
        status.days_held += 1

        # --- 1. 硬性止损：跌破入场K线下方位 ---
        if c < status.stop_price:
            return ExitType.STOP_LOSS, f"收盘价{c:.2f}跌破止损位{status.stop_price:.2f}"

        # --- 2. 错判B1及时离场 ---
        # 失败迹象B：次日高开低走长阴线 (砸盘)
        if status.days_held == 1:
            if o > status.entry_price and c < o and (o - c)/o > 0.03:
                return ExitType.FAILED_B1, "次日高开低走长阴线砸盘"
        
        # 失败迹象A：长时间无中长阳确认 (横盘无力)
        if status.days_held >= 5 and not status.has_sold_half:
            if status.consecutive_above_bbi < 1:
                return ExitType.FAILED_B1, "入场后长时间无中长阳确认"

        # --- 3. 止盈与减仓逻辑 ---
        if not status.has_sold_half:
            # 策略：横穿BBI中长阳(约5%) 或 站稳BBI之上2天
            if (c > bbi and change_pct >= 5.0) or (status.consecutive_above_bbi >= 2):
                status.has_sold_half = True
                return ExitType.TAKE_PROFIT_HALF, "满足减仓条件(中长阳或站稳BBI)"
        else:
            # 减仓后：若再出现长阳，卖掉另一半
            if change_pct >= 5.0:
                return ExitType.TAKE_PROFIT_ALL, "减仓后再现长阳，落袋为安"

        # --- 4. BBI离场信号 ---
        if c < bbi:
            status.consecutive_below_bbi += 1
            status.consecutive_above_bbi = 0
        else:
            status.consecutive_above_bbi += 1
            status.consecutive_below_bbi = 0

        # 规则：连续两日收盘跌破BBI线，果断离场
        if status.consecutive_below_bbi >= 2:
            return ExitType.BBI_EXIT, "股价连续两日收盘跌破BBI线"

        return ExitType.NONE, "继续持仓"

# === 测试模块 ===
if __name__ == "__main__":
    print("开始测试 B1 风控管理器逻辑...\n")
    
    manager = StockRiskManager(tick_size=0.01, ticks_below=5)
    
    # 模拟场景：入场
    entry_low_price = 19.50
    entry_price = 20.00
    stop_val = manager.get_initial_stop(entry_low_price)
    
    # 初始化持仓状态
    my_status = RiskStatus(
        entry_price=entry_price,
        entry_low=entry_low_price,
        stop_price=stop_val
    )
    
    print(f"入场价: {entry_price}, 入场K最低价: {entry_low_price}")
    print(f"设定硬止损位: {stop_val:.2f} (下方5个价位)")

    # 模拟数据流
    test_days = [
        # 第1天：微涨
        {'close': 20.10, 'open': 20.00, 'high': 20.20, 'low': 19.90, 'bbi': 19.80, 'change_pct': 0.5},
        # 第2天：大涨（触发止盈一半）
        {'close': 21.20, 'open': 20.20, 'high': 21.30, 'low': 20.10, 'bbi': 20.00, 'change_pct': 5.5},
        # 第3天：回调但未破BBI
        {'close': 20.80, 'open': 21.10, 'high': 21.20, 'low': 20.70, 'bbi': 20.20, 'change_pct': -1.8},
        # 第4天：跌破BBI
        {'close': 20.10, 'open': 20.80, 'high': 20.90, 'low': 20.00, 'bbi': 20.30, 'change_pct': -3.3},
        # 第5天：再次收在BBI下方（触发离场）
        {'close': 19.90, 'open': 20.10, 'high': 20.20, 'low': 19.80, 'bbi': 20.40, 'change_pct': -1.0},
    ]

    for i, day_data in enumerate(test_days):
        action, reason = manager.evaluate_risk(day_data, my_status)
        print(f"Day {i+1}: 价格={day_data['close']}, BBI={day_data['bbi']}, 判定={action.value}, 原因={reason}")
        if action == ExitType.TAKE_PROFIT_ALL or action == ExitType.BBI_EXIT or action == ExitType.STOP_LOSS:
            print(">>> 交易结束")
            break