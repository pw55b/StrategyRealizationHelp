"""
知行超级B1策略 - 主程序
支持单个股票标的测试，集成BBI、KDJ及缩量分析
"""

import os
import sys
PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

import pandas as pd
import numpy as np
import logging
import argparse
from datetime import datetime
from typing import Dict, Any

# 导入适配后的 B1 模块
from src.data_fetcher import DataFetcher
from src.data_processor import DataProcessor
from src.performance_analyzer import PerformanceVisualizer
from config import get_config, get_instrument_config, get_paths

# 设置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

class SuperB1Strategy:
    """知行超级B1策略实现类"""
    
    def __init__(self, symbol: str = '600549.SH', data_source: str = 'akshare'):
            self.symbol = symbol
            self.data_source = data_source
            
            # --- 统一变量名 ---
            self.base_cfg = get_config('base')       # 修改这里：从 config 改为 base_cfg
            self.strat_cfg = get_config('strategy')
            self.inst_cfg = get_instrument_config(symbol)
            
            # 如果你其他地方还用了 self.config，可以加这一行做兼容
            self.config = self.base_cfg 
            
            # 初始化各模块
            self.data_fetcher = DataFetcher(data_source)
            self.data_processor = DataProcessor()
            self.visualizer = PerformanceVisualizer()
            
            logger.info(f"B1策略初始化完成，品种: {symbol}, 数据源: {data_source}")

    def prepare_data(self, start_date: str, end_date: str) -> pd.DataFrame:
        """准备符合 B1 要求的指标数据"""
        logger.info(f"准备数据: {start_date} 至 {end_date}")
        
        # 1. 获取原始数据 (支持股票前复权)
        raw_data = self.data_fetcher.fetch_data(self.symbol, start_date, end_date)
        if raw_data is None or raw_data.empty:
            raise ValueError("未能获取到有效行情数据")

        # 2. 计算 BBI、KDJ 及 缩量状态 (由 DataProcessor 内部读取 config)
        processed_data = self.data_processor.prepare_b1_data(raw_data)
        
        return processed_data

    def backtest(self, data: pd.DataFrame) -> Dict[str, Any]:
            """
            执行 B1 策略回测逻辑 (冷却期优化版)
            优化：引入 last_exit_date，解决卖出后在同个信号区间内反复入场的问题
            """
            # 1. 基础参数初始化
            initial_capital = self.base_cfg['initial_capital']
            capital = initial_capital
            position = 0
            trades = []
            equity_curve = []
            benchmark_curve = [] 
    
            j_limit = self.strat_cfg['j_threshold']
            first_price = data.iloc[0]['close']
            
            # --- 核心优化：记录上次离场日期 ---
            last_exit_date = None 
            
            # 2. 核心交易循环
            for i in range(len(data)):
                row = data.iloc[i]
                date = row['date']
                close = row['close']
    
                # --- A. 持仓风控逻辑 (先检查卖出) ---
                if position > 0:
                    current_trade = trades[-1]
                    exit_reason = None
                    
                    # 规则1：价格止损
                    if row['low'] < current_trade['stop_loss']:
                        exit_reason = "止损(K线低点)"
                    # 规则2：趋势离场
                    elif close < row['bbi']:
                        exit_reason = "破BBI离场"
    
                    if exit_reason:
                        sell_fee = close * position * (self.base_cfg['commission_rate'] + self.base_cfg['tax_rate'])
                        capital += (close * position - sell_fee)
                        
                        current_trade.update({
                            'exit_date': date,
                            'exit_price': close,
                            'pnl': (close * position - sell_fee) - (current_trade['entry_price'] * position),
                            'reason': exit_reason
                        })
                        logger.info(f"[{date.date()}] {exit_reason}卖出: {close:.2f}")
                        
                        # --- 核心优化：卖出时更新离场日期 ---
                        position = 0
                        last_exit_date = date 
    
                # --- B. 买入信号探测 (增加冷却期判断) ---
                if position == 0:
                    # 优化判断：只有当前日期大于上次离场日期，才允许再次买入
                    # 这样可以有效防止在同一个下跌/震荡波段内因J值持续低迷而反复开仓
                    is_cooldown_over = (last_exit_date is None) or (date > last_exit_date)
                    
                    if row['j'] < j_limit and row['is_low_vol'] and is_cooldown_over:
                        max_buy = (capital * self.base_cfg.get('max_position_pct', 0.95)) // (close * 100) * 100
                        if max_buy > 0:
                            position = max_buy
                            buy_cost = close * position * self.base_cfg['commission_rate']
                            capital -= (close * position + buy_cost)
                            
                            trades.append({
                                'entry_date': date,
                                'entry_price': close,
                                'size': position,
                                'stop_loss': row['low'] - (self.inst_cfg['tick_size'] * 3)
                            })
                            logger.info(f"[{date.date()}] B1买入信号: {close:.2f}")
    
                # --- C. 每日资产统计 ---
                current_total = capital + (position * close)
                equity_curve.append(current_total)
                bench_total = initial_capital * (close / first_price)
                benchmark_curve.append(bench_total)
    
            # 3. 封装结果
            equity_df = pd.DataFrame({
                'strategy': equity_curve,
                'benchmark': benchmark_curve
            }, index=data['date'])
    
            return {
                'initial_capital': initial_capital,
                'final_capital': capital + (position * data.iloc[-1]['close']),
                'trades': trades,
                'equity_df': equity_df
            }

    def run(self, start_date: str, end_date: str):
            # 1. 获取数据与回测
            data = self.prepare_data(start_date, end_date)
            results = self.backtest(data)
            
            # 2. 补全绘图所需属性
            self.visualizer.symbol = self.symbol 
            self.visualizer.paths = get_paths()
            
            # 3. 准备交易数据 DataFrame (绘图通常需要 DataFrame 格式)
            trades_list = results.get('trades', [])
            trades_df = pd.DataFrame(trades_list)
            
            # --- 绘图顺序建议：先看复盘，再看绩效 ---
            
            # A. K线复盘图 (最重要，放在第一个展示)
            if not trades_df.empty:
                # 过滤出已完成的交易（有卖出日期的）
                completed_trades = trades_df[trades_df['exit_date'].notna()].copy()
                self.visualizer.plot_kline_replay(data, completed_trades, results['equity_df'])
            
            # B. 收益对比图
            self.visualizer.plot_equity_curve(results['equity_df'])
            
            # C. 绩效分析图组 (确保你的 PerformanceVisualizer 有这些方法)
            try:
                self.visualizer.plot_drawdown_chart(results['equity_df']) # 注意方法名是否带 plot_
                self.visualizer.plot_trade_distribution(trades_list)
            except AttributeError as e:
                logger.warning(f"绘图组件缺少部分高级功能: {e}")
    
            # 4. 打印对比报告
            self._print_final_comparison(results)

    def _print_final_comparison(self, results):
        """抽离打印逻辑，保持代码整洁"""
        equity = results['equity_df']
        initial = results['initial_capital']
        
        final_strat_ret = (equity['strategy'].iloc[-1] / initial - 1) * 100
        final_stock_ret = (equity['benchmark'].iloc[-1] / initial - 1) * 100
        
        print("\n" + "="*45)
        print(f"【知行超级B1策略 - 回测报告】")
        print(f"标的代码: {self.symbol}")
        print(f"策略最终收益: {final_strat_ret:.2f}%")
        print(f"股票同期收益: {final_stock_ret:.2f}%")
        print(f"超额收益(Alpha): {final_strat_ret - final_stock_ret:.2f}%")
        print(f"总交易次数: {len(results['trades'])}")
        print("="*45 + "\n")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description='知行超级B1策略回测')
    parser.add_argument('--symbol', type=str, default='600549.SH')
    parser.add_argument('--start', type=str, default='2024-01-01')
    parser.add_argument('--end', type=str, default='2025-12-31')
    args = parser.parse_args()

    strategy = SuperB1Strategy(symbol=args.symbol)
    strategy.run(args.start, args.end)