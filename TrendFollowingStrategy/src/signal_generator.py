import pandas as pd
import numpy as np
import logging
from typing import Dict, Any, Optional
from dataclasses import dataclass
from enum import Enum

# 设置日志
logging.basicConfig(level=logging.INFO, format='%(message)s')
logger = logging.getLogger(__name__)

class SignalType(Enum):
    BUY = 1      # 触发B1买点
    SELL = -1    # 评分过低建议卖出
    HOLD = 0     # 持仓
    WAIT = None  # 观望

class StockB1SignalGenerator:
    """
    知行超级B1策略信号生成器
    适配股票：厦门钨业 (600549.SH)
    """
    
    def __init__(self):
        # 基础周期参数
        self.n = 20
        self.m = 50

    def calculate_indicators(self, df: pd.DataFrame) -> pd.DataFrame:
        """计算策略所需的所有技术指标"""
        df = df.copy()
        c = df['close']
        l = df['low']
        h = df['high']
        v = df['volume']

        # 1. 趋势线计算
        # 趋势白线: EMA(EMA(CLOSE,10),10)
        df['white_line'] = c.ewm(span=10, adjust=False).mean().ewm(span=10, adjust=False).mean()
        # 大哥黄线: (MA14+MA28+MA57+MA114)/4
        df['yellow_line'] = (c.rolling(14).mean() + c.rolling(28).mean() + 
                             c.rolling(57).mean() + c.rolling(114).mean()) / 4
        # BBI: (MA3+MA6+MA12+MA24)/4
        df['bbi'] = (c.rolling(3).mean() + c.rolling(6).mean() + 
                     c.rolling(12).mean() + c.rolling(24).mean()) / 4

        # 2. KDJ 计算 (9,3,3)
        low_list = l.rolling(9).min()
        high_list = h.rolling(9).max()
        rsv = (c - low_list) / (high_list - low_list) * 100
        df['k'] = rsv.ewm(com=2, adjust=False).mean()
        df['d'] = df['k'].ewm(com=2, adjust=False).mean()
        df['j'] = 3 * df['k'] - 2 * df['d']

        # 3. RSI 计算 (3日)
        diff = c.diff()
        gain = diff.where(diff > 0, 0)
        loss = -diff.where(diff < 0, 0)
        avg_gain = gain.rolling(3).mean()
        avg_loss = loss.rolling(3).mean()
        rs = avg_gain / avg_loss
        df['rsi3'] = 100 - (100 / (1 + rs))

        # 4. 辅助判定：缩量、振幅、十字星
        df['amp'] = (h - l) / l * 100
        df['change_pct'] = (c / c.shift(1) - 1) * 100
        df['is_star'] = (c > c.shift(1)) & ((c - df['open']).abs() / df['open'] * 100 < 1.8)
        
        # 缩量: (VOL < HHV(VOL, 20) * 0.416)
        hhv_v20 = v.rolling(20).max()
        df['is_low_vol'] = v < hhv_v20 * 0.416
        
        return df

    def generate_signals(self, df: pd.DataFrame) -> pd.DataFrame:
        """生成交易信号与评分"""
        df = self.calculate_indicators(df)
        
        # 趋势定义
        df['is_up_trend'] = (df['white_line'] >= df['yellow_line']) & \
                            ((df['close'] >= df['yellow_line']) | (df['close'] > df['yellow_line'] * 0.975))

        # 信号判定逻辑 (以“超卖缩量B”和“原始B1”为核心)
        # 条件：上涨趋势 + (J<14 或 RSI<23) + 缩量 + 振幅可控
        buy_cond = df['is_up_trend'] & \
                   ((df['j'] < 14) | (df['rsi3'] < 23)) & \
                   (df['is_low_vol']) & \
                   (df['amp'] < 5.5)
        
        df['signal'] = 0
        df.loc[buy_cond, 'signal'] = 1
        
        # 持股分数计算 (0-5分)
        # $X = (C \ge C_{ref}) + (V \le V_{ref}) + (C \ge WhiteLine) + (J > K) + (WhiteLine \ge WhiteLine_{ref})$
        df['score'] = (df['close'] >= df['close'].shift(1)).astype(int) + \
                      (df['volume'] <= df['volume'].shift(1)).astype(int) + \
                      (df['close'] >= df['white_line']).astype(int) + \
                      (df['j'] > df['k']).astype(int) + \
                      (df['white_line'] >= df['white_line'].shift(1)).astype(int)
        
        return df

# === 测试模块：可独立运行 ===
# === 剧本式测试模块：强制模拟一个完美的B1买入点 ==
# === 剧本式测试模块：修正版（增加诊断功能） ===
if __name__ == "__main__":
    print("正在模拟‘厦门钨业’完美B1信号场景（修正版）...")
    
    np.random.seed(42)
    dates = pd.date_range(start='2025-01-01', periods=150)
    
    # 模拟价格：前110天缓涨，后5天小幅缩量回调
    prices = [20.0]
    for i in range(1, 150):
        if i < 110:
            prices.append(prices[-1] * 1.005) 
        elif i < 115:
            # 修正点：每天只跌1.5%，保证价格在黄线0.975分界线之上
            prices.append(prices[-1] * 0.985)  
        else:
            prices.append(prices[-1] * 1.001)
            
    test_df = pd.DataFrame({
        'date': dates,
        'open': [p * 0.999 for p in prices],
        'high': [p * 1.002 for p in prices],
        'low': [p * 0.998 for p in prices],
        'close': prices,
        'volume': [200000.0] * 150
    })

    # 制造触发点
    trigger_idx = 115
    test_df.loc[trigger_idx, 'volume'] = 40000.0 # 缩量
    
    generator = StockB1SignalGenerator()
    results = generator.generate_signals(test_df)

    # --- 增加诊断逻辑 ---
    target = results.iloc[trigger_idx]
    print("\n[第115天 条件诊断]:")
    print(f"1. 趋势线 (白 >= 黄): {target['white_line']:.2f} >= {target['yellow_line']:.2f} -> {target['white_line'] >= target['yellow_line']}")
    print(f"2. 价格安全线 (C >= 黄*0.975): {target['close']:.2f} >= {target['yellow_line']*0.975:.2f} -> {target['close'] >= target['yellow_line']*0.975}")
    print(f"3. 超卖判定 (J < 14): {target['j']:.2f} < 14 -> {target['j'] < 14}")
    print(f"4. 缩量判定 (is_low_vol): {target['is_low_vol']} -> {target['is_low_vol']}")

    signals = results[results['signal'] == 1]
    if not signals.empty:
        print(f"\n✅ 捕获成功！信号日期: {signals['date'].dt.date.iloc[0]}")
    else:
        print("\n❌ 仍然没有信号，请根据上方诊断结果调整数据。")