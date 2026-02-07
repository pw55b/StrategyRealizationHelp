import pandas as pd
import numpy as np
import logging
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
import seaborn as sns
from typing import Dict, Any

# 设置日志和字体
logging.basicConfig(level=logging.INFO)
plt.rcParams['font.sans-serif'] = ['SimHei'] 
plt.rcParams['axes.unicode_minus'] = False

class PerformanceVisualizer:
    """全功能绩效可视化器：支持统计图表 + K线复盘"""
    
    def __init__(self, figsize=(12, 6)):
        self.figsize = figsize

    # --- 原有视图：权益曲线 ---
    def plot_equity_curve(self, equity_df: pd.DataFrame):
        """
        绘制策略权益曲线与基准收益曲线对比
        """
        # 确保 symbol 属性存在，不存在就用 "未知品种"
        symbol_name = getattr(self, 'symbol', '未知品种')

        plt.figure(figsize=(12, 6))
        
        # 计算百分比收益率，使对比更直观
        strategy_ret = (equity_df['strategy'] - equity_df['strategy'].iloc[0]) / equity_df['strategy'].iloc[0] * 100
        benchmark_ret = (equity_df['benchmark'] - equity_df['benchmark'].iloc[0]) / equity_df['benchmark'].iloc[0] * 100
        
        plt.plot(strategy_ret, label='知行超级B1策略', color='red', linewidth=2)
        plt.plot(benchmark_ret, label=f'基准持仓 ({self.symbol})', color='gray', linestyle='--', alpha=0.7)
        
        plt.title(f"策略收益率对比图 - {self.symbol}")
        plt.xlabel("日期")
        plt.ylabel("累计收益率 (%)")
        plt.legend()
        plt.grid(True, alpha=0.3)
        
        # 保存图片
        save_path = self.paths['results_dir'] / f"{self.symbol}_performance.png"
        plt.savefig(save_path)
        plt.show()

    # --- 原有视图：回撤图 ---
    def drawdown_chart(self, equity_curve: pd.Series):
        plt.figure(figsize=self.figsize)
        rolling_max = equity_curve.cummax()
        drawdown = (equity_curve - rolling_max) / rolling_max
        drawdown.plot(kind='area', color='red', alpha=0.3)
        plt.title("历史回撤图 (Drawdown)")
        plt.ylabel("回撤比例")
        plt.grid(True, alpha=0.3)
        plt.show()

    # --- 原有视图：交易盈亏分布 ---
    def trade_distribution(self, trades: pd.DataFrame):
        plt.figure(figsize=self.figsize)
        if not trades.empty:
            sns.histplot(trades['pnl'], kde=True, color='purple')
        plt.title("单笔交易盈亏分布")
        plt.xlabel("盈亏金额")
        plt.show()

    # --- 原有视图：月度胜率热力图 ---
    def monthly_performance_heatmap(self, trades: pd.DataFrame):
        if trades.empty: return
        trades['month'] = trades['exit_date'].dt.month
        trades['year'] = trades['exit_date'].dt.year
        monthly_pnl = trades.groupby(['year', 'month'])['pnl'].sum().unstack()
        plt.figure(figsize=(10, 5))
        sns.heatmap(monthly_pnl, annot=True, fmt=".0f", cmap='RdYlGn', center=0)
        plt.title("月度盈亏热力图")
        plt.show()

    # --- 新增视图：K线复盘 + BBI + KDJ + 收益率 ---
# --- 修改后的视图：增加 equity_df 参数 ---
    def plot_kline_replay(self, df: pd.DataFrame, trades: pd.DataFrame, equity_df: pd.DataFrame):
        """
        绘制详细K线图
        df包含: date, open, high, low, close, volume, bbi, k, d, j
        equity_df包含: strategy, benchmark (由backtest函数返回)
        """
        fig = plt.figure(figsize=(16, 12), dpi=100)
        gs = fig.add_gridspec(4, 1, height_ratios=[3, 1, 1, 1.5], hspace=0.3)
        
        ax1 = fig.add_subplot(gs[0]) # K线 + BBI
        ax2 = fig.add_subplot(gs[1], sharex=ax1) # 成交量
        ax3 = fig.add_subplot(gs[2], sharex=ax1) # KDJ
        ax4 = fig.add_subplot(gs[3], sharex=ax1) # 收益率对比

        # 1. K线绘制 (保持原样)
        up = df[df.close >= df.open]
        down = df[df.close < df.open]
        ax1.bar(up['date'], up['close']-up['open'], 0.6, bottom=up['open'], color='red')
        ax1.vlines(up['date'], up['low'], up['high'], color='red')
        ax1.bar(down['date'], down['open']-down['close'], 0.6, bottom=down['close'], color='green')
        ax1.vlines(down['date'], down['low'], down['high'], color='green')
        
        # 2. BBI线 (保持原样)
        ax1.plot(df['date'], df['bbi'], label='BBI', color='blue', linewidth=1.5)
        
        # 3. 交易点标注 (保持原样)
        for _, t in trades.iterrows():
            ax1.annotate('B1入', xy=(t['entry_date'], t['entry_price']), xytext=(0, -20),
                         textcoords='offset points', arrowprops=dict(arrowstyle='->', color='red'), color='red')
            # 这里的 exit_date 有可能为 NaT (持仓中)，增加判断防止报错
            if pd.notna(t['exit_date']):
                ax1.annotate('离场', xy=(t['exit_date'], t['exit_price']), xytext=(0, 20),
                             textcoords='offset points', arrowprops=dict(arrowstyle='->', color='green'), color='green')

        # 4. 成交量 (保持原样)
        ax2.bar(df['date'], df['volume'], color='gray', alpha=0.4)
        ax2.set_title("成交量", loc='left')

        # 5. KDJ (保持原样)
        ax3.plot(df['date'], df['k'], label='K', alpha=0.5)
        ax3.plot(df['date'], df['d'], label='D', alpha=0.5)
        ax3.plot(df['date'], df['j'], label='J', color='purple')
        ax3.axhline(14, color='red', linestyle='--', alpha=0.3)
        ax3.set_title("KDJ (9,3,3)", loc='left')

        # 6. 【修改重点】期间累计收益对比 (策略 vs 买入不动)
        # 计算百分比收益率：(当前价值 / 初始价值 - 1) * 100
        strat_ret = (equity_df['strategy'] / equity_df['strategy'].iloc[0] - 1) * 100
        bench_ret = (equity_df['benchmark'] / equity_df['benchmark'].iloc[0] - 1) * 100
        
        # 绘制策略收益（实线 + 填充）
        ax4.plot(df['date'], strat_ret, color='red', label='B1策略收益%', linewidth=2)
        ax4.fill_between(df['date'], 0, strat_ret, color='red', alpha=0.1)
        
        # 绘制买入不动基准收益（灰色虚线）
        ax4.plot(df['date'], bench_ret, color='gray', linestyle='--', label='买入不动(基准)%', alpha=0.8)
        
        ax4.set_title("累计收益率对比 (%)", loc='left')
        ax4.axhline(0, color='black', lw=1, alpha=0.3) # 增加0轴参考线
        ax4.legend(loc='upper left')
        ax4.grid(True, axis='y', alpha=0.3)

        plt.xticks(rotation=45)
        plt.show()

# === 完整测试逻辑 ===
if __name__ == "__main__":
    # 构造模拟数据
    dates = pd.date_range('2025-01-01', periods=100)
    data = pd.DataFrame({
        'date': dates,
        'open': np.linspace(20, 30, 100) + np.random.randn(100),
        'close': np.linspace(20, 30, 100) + np.random.randn(100),
        'volume': np.random.randint(1000, 5000, 100),
    })
    data['high'] = data['close'] + 0.5
    data['low'] = data['close'] - 0.5
    data['bbi'] = data['close'].rolling(10).mean()
    data['k'], data['d'], data['j'] = 50, 50, np.random.randint(0, 100, 100)
    
    # 模拟交易记录
    test_trades = pd.DataFrame([{
        'entry_date': dates[20], 'exit_date': dates[40],
        'entry_price': 22.0, 'exit_price': 26.0, 'pnl': 4000
    }, {
        'entry_date': dates[60], 'exit_date': dates[80],
        'entry_price': 27.0, 'exit_price': 25.0, 'pnl': -2000
    }])
    
    # 模拟权益曲线
    equity_curve = pd.Series(np.cumsum(np.random.randn(100) * 100) + 100000, index=dates)

    # 运行所有测试视图
    visualizer = PerformanceVisualizer()
    
    print("\n1. 绘制权益曲线...")
    visualizer.plot_equity_curve(equity_curve)
    
    print("2. 绘制回撤图...")
    visualizer.drawdown_chart(equity_curve)
    
    print("3. 绘制交易分布图...")
    visualizer.trade_distribution(test_trades)
    
    print("4. 绘制月度热力图...")
    visualizer.monthly_performance_heatmap(test_trades)
    
    print("5. 绘制新增：K线复盘大图 (包含BBI, KDJ, 成交量, 收益率)...")
    visualizer.plot_kline_replay(data, test_trades)
    
    print("\n所有绩效视图测试完成!")