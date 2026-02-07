import pandas as pd
import numpy as np
import logging
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
import seaborn as sns
from datetime import datetime

# 设置日志和字体
logging.basicConfig(level=logging.INFO)
plt.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei', 'DejaVu Sans']
plt.rcParams['axes.unicode_minus'] = False

class PerformanceVisualizer:
    """全功能绩效可视化器：整合统计报表与实战K线复盘"""
    
    def __init__(self, figsize=(12, 6)):
        self.figsize = figsize

    def plot_equity_curve(self, equity_curve: pd.Series):
        plt.figure(figsize=self.figsize)
        equity_curve.plot(color='#1f77b4', linewidth=2)
        plt.title("账户权益曲线 (Equity Curve)", fontsize=14)
        plt.ylabel("资金总额")
        plt.grid(True, alpha=0.3)
        plt.show()

    def drawdown_chart(self, equity_curve: pd.Series):
        plt.figure(figsize=self.figsize)
        rolling_max = equity_curve.cummax()
        drawdown = (equity_curve - rolling_max) / rolling_max
        drawdown.plot(kind='area', color='#d62728', alpha=0.3)
        plt.title("历史回撤百分比 (Drawdown %)", fontsize=14)
        plt.show()

    def trade_distribution(self, trades: pd.DataFrame):
        plt.figure(figsize=self.figsize)
        if not trades.empty:
            sns.histplot(trades['pnl'], kde=True, color='#9467bd')
        plt.title("交易盈亏金额分布", fontsize=14)
        plt.show()

    def monthly_performance_heatmap(self, trades: pd.DataFrame):
        if trades.empty: return
        trades = trades.copy()
        trades['exit_date'] = pd.to_datetime(trades['exit_date'])
        trades['year'] = trades['exit_date'].dt.year
        trades['month'] = trades['exit_date'].dt.month
        pivot = trades.groupby(['year', 'month'])['pnl'].sum().unstack().fillna(0)
        plt.figure(figsize=(10, 6))
        sns.heatmap(pivot, annot=True, fmt=".0f", cmap='RdYlGn', center=0)
        plt.title("月度盈亏热力图", fontsize=14)
        plt.show()

    def plot_kline_replay(self, df: pd.DataFrame, trades: pd.DataFrame):
        fig = plt.figure(figsize=(16, 14), dpi=100)
        gs = fig.add_gridspec(4, 1, height_ratios=[3, 1, 1, 1.5], hspace=0.3)
        
        ax1 = fig.add_subplot(gs[0])
        ax2 = fig.add_subplot(gs[1], sharex=ax1)
        ax3 = fig.add_subplot(gs[2], sharex=ax1)
        ax4 = fig.add_subplot(gs[3], sharex=ax1)

        # K线
        up = df[df.close >= df.open]
        down = df[df.close < df.open]
        ax1.bar(up['date'], up['close']-up['open'], 0.6, bottom=up['open'], color='red')
        ax1.vlines(up['date'], up['low'], up['high'], color='red')
        ax1.bar(down['date'], down['open']-down['close'], 0.6, bottom=down['close'], color='green')
        ax1.vlines(down['date'], down['low'], down['high'], color='green')
        
        ax1.plot(df['date'], df['bbi'], label='BBI', color='#1f77b4', linewidth=1.8)
        
        for i, t in trades.iterrows():
            ax1.annotate('B1入场', xy=(t['entry_date'], t['entry_price']), xytext=(0, -30),
                         textcoords='offset points', arrowprops=dict(arrowstyle='->', color='red'), color='red')
            ax1.annotate('离场', xy=(t['exit_date'], t['exit_price']), xytext=(0, 30),
                         textcoords='offset points', arrowprops=dict(arrowstyle='->', color='green'), color='green')

        ax2.bar(df['date'], df['volume'], color='#7f7f7f', alpha=0.3)
        ax3.plot(df['date'], df['j'], color='purple', label='J线')
        ax3.axhline(14, color='red', linestyle='--', alpha=0.4)

        # 累计收益率
        df['strat_ret'] = 0.0
        for _, t in trades.iterrows():
            mask = (df['date'] >= t['entry_date']) & (df['date'] <= t['exit_date'])
            df.loc[mask, 'strat_ret'] = (t['exit_price']/t['entry_price'] - 1) / (mask.sum() or 1)
        
        cum_ret = (1 + df['strat_ret']).cumprod() - 1
        ax4.plot(df['date'], cum_ret * 100, color='#ff7f0e', linewidth=2)
        ax4.fill_between(df['date'], 0, cum_ret * 100, color='#ff7f0e', alpha=0.15)
        ax4.set_ylabel("收益率 (%)")

        ax1.set_title("知行超级B1策略 - 实战复盘大图", fontsize=15, fontweight='bold')
        plt.show()

# === 修正后的集成测试模块 ===
if __name__ == "__main__":
    print(">>> 开始执行全功能可视化测试...")
    
    # 模拟数据
    dates = pd.date_range(datetime.now().date() - pd.Timedelta(days=100), periods=100)
    data = pd.DataFrame({
        'date': dates,
        'open': np.linspace(20, 35, 100) + np.random.randn(100),
        'close': np.linspace(20, 35, 100) + np.random.randn(100),
        'volume': np.random.randint(1000, 5000, 100),
    })
    data['high'] = data[['open', 'close']].max(axis=1) + 0.5
    data['low'] = data[['open', 'close']].min(axis=1) - 0.5
    
    # --- 修复点：使用新的 bfill() 方法 ---
    data['bbi'] = data['close'].rolling(10).mean().bfill()
    
    data['k'], data['d'] = 50, 50
    data['j'] = np.random.randint(20, 80, 100)
    data.loc[18:22, 'j'] = np.random.randint(5, 13, 5)

    test_trades = pd.DataFrame([
        {'entry_date': dates[20], 'exit_date': dates[35], 'entry_price': 22.5, 'exit_price': 28.0, 'pnl': 5500},
        {'entry_date': dates[60], 'exit_date': dates[70], 'entry_price': 30.2, 'exit_price': 29.0, 'pnl': -1200}
    ])
    test_trades['exit_date'] = pd.to_datetime(test_trades['exit_date'])

    equity_curve = pd.Series(np.cumsum(np.random.randn(100) * 200 + 50) + 100000, index=dates)

    visualizer = PerformanceVisualizer()
    
    # 依次展示
    visualizer.plot_equity_curve(equity_curve)
    visualizer.drawdown_chart(equity_curve)
    visualizer.trade_distribution(test_trades)
    visualizer.monthly_performance_heatmap(test_trades)
    visualizer.plot_kline_replay(data, test_trades)
    
    print("\n>>> 所有视图展示完毕。")