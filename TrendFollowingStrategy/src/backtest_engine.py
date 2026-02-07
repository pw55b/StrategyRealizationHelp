"""
知行超级B1策略 - 回测引擎
串联数据获取、处理、风控与可视化
"""

import pandas as pd
import logging
from config import get_config, get_instrument_config
from src.data_fetcher_b1 import DataFetcher
from src.data_processor import DataProcessor
# 假设你已经有了这些类，如果没有，我们可以接下来写
# from src.signal_generator import SignalGenerator 
# from src.risk_manager import RiskManager
from src.performance_analyzer import PerformanceVisualizer

logger = logging.getLogger(__name__)

class BacktestEngine:
    def __init__(self, symbol: str, start_date: str, end_date: str):
        self.symbol = symbol
        self.start_date = start_date
        self.end_date = end_date
        
        # 1. 加载配置
        self.base_cfg = get_config('base')
        self.inst_cfg = get_instrument_config(symbol)
        self.strat_cfg = get_config('strategy')
        
        # 2. 初始化组件
        self.fetcher = DataFetcher(data_source=self.base_cfg['data_source'])
        self.processor = DataProcessor()
        self.visualizer = PerformanceVisualizer()
        
        # 交易状态记录
        self.cash = self.base_cfg['initial_capital']
        self.position = 0
        self.trades = []
        self.equity_curve = []

    def run(self):
        logger.info(f">>> 开始回测: {self.symbol} ({self.start_date} 至 {self.end_date})")

        # --- A. 数据准备阶段 ---
        raw_df = self.fetcher.fetch_data(self.symbol, self.start_date, self.end_date)
        if raw_df is None or raw_df.empty:
            logger.error("无法获取数据，回测终止。")
            return
        
        # 计算 BBI, KDJ, 缩量等 B1 指标
        df = self.processor.prepare_b1_data(raw_df)

        # --- B. 核心交易循环 (逐日模拟) ---
        for i in range(1, len(df)):
            curr_row = df.iloc[i]
            prev_row = df.iloc[i-1]
            date = curr_row['date']

            if self.position == 0:
                # --- 买入逻辑 (探测B1信号) ---
                # 信号条件：J值超卖且极度缩量
                if curr_row['j'] < self.strat_cfg['j_threshold'] and curr_row['is_low_vol']:
                    # 确定买入量 (一手100股)
                    can_buy_shares = (self.cash * self.base_cfg['max_position_pct']) // (curr_row['close'] * 100) * 100
                    if can_buy_shares > 0:
                        self.position = can_buy_shares
                        entry_price = curr_row['close']
                        self.cash -= self.position * entry_price * (1 + self.base_cfg['commission_rate'])
                        
                        self.trades.append({
                            'entry_date': date,
                            'entry_price': entry_price,
                            'shares': self.position,
                            'stop_loss': curr_row['low'] - (self.inst_cfg['tick_size'] * 3) # 只输一根K线
                        })
                        logger.info(f"[{date.date()}] B1信号买入: {entry_price}, 止损价: {self.trades[-1]['stop_loss']}")

            else:
                # --- 持仓风控逻辑 ---
                last_trade = self.trades[-1]
                
                # 1. 止损触发：触及前一根K线低点
                if curr_row['low'] < last_trade['stop_loss']:
                    exit_reason = "止损离场"
                    self._execute_sell(curr_row['close'], date, exit_reason)
                
                # 2. 离场触发：收盘有效跌破BBI线
                elif curr_row['close'] < curr_row['bbi']:
                    exit_reason = "破BBI线离场"
                    self._execute_sell(curr_row['close'], date, exit_reason)

            # 记录每日权益
            daily_equity = self.cash + self.position * curr_row['close']
            self.equity_curve.append({'date': date, 'equity': daily_equity})

        # --- C. 结果展示阶段 ---
        self._show_results(df)

    def _execute_sell(self, price, date, reason):
        sell_amount = self.position * price * (1 - self.base_cfg['commission_rate'] - self.base_cfg['tax_rate'])
        self.cash += sell_amount
        
        self.trades[-1].update({
            'exit_date': date,
            'exit_price': price,
            'pnl': sell_amount - (self.trades[-1]['shares'] * self.trades[-1]['entry_price']),
            'reason': reason
        })
        logger.info(f"[{date.date()}] {reason} 卖出: {price}, 收益: {self.trades[-1]['pnl']:.2f}")
        self.position = 0

    def _show_results(self, df):
        # 转换数据格式
        equity_df = pd.DataFrame(self.equity_curve).set_index('date')['equity']
        trades_df = pd.DataFrame([t for t in self.trades if 'exit_date' in t])
        
        # 调用可视化模块
        self.visualizer.plot_kline_replay(df, trades_df)
        self.visualizer.plot_equity_curve(equity_df)
        logger.info(">>> 回测完成，报告已生成。")

if __name__ == "__main__":
    # 执行回测：以厦门钨业为例
    engine = BacktestEngine('600549.SH', '2024-01-01', '2025-01-01')
    engine.run()