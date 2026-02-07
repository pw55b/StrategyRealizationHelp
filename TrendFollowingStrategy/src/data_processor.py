"""
知行超级B1策略 - 数据处理器
实现BBI计算、KDJ计算、缩量特征提取
已接入 config 统一配置管理
"""

import pandas as pd
import numpy as np
import logging
from typing import Optional, Dict, Any
# 接入统一配置接口
from config import get_config

# 设置日志
logger = logging.getLogger(__name__)

class DataProcessor:
    """数据处理器 - 负责计算B1策略所需的技术指标"""
    
    def __init__(self):
        # 初始化时从 config 读取策略参数
        self.strat_cfg = get_config('strategy')
        
        # 获取 BBI 周期列表，默认 [3, 6, 12, 24]
        self.bbi_periods = self.strat_cfg.get('bbi_periods', [3, 6, 12, 24])
        
        # 获取 KDJ 参数，默认 (9, 3, 3)
        kdj_params = self.strat_cfg.get('kdj_params', (9, 3, 3))
        self.kdj_n = kdj_params[0]
        self.kdj_m1 = kdj_params[1]
        self.kdj_m2 = kdj_params[2]
        
        # 获取缩量比例阈值，默认 0.416
        self.vol_ratio_limit = self.strat_cfg.get('vol_ratio_limit', 0.416)

    def calculate_bbi(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        根据配置的周期动态计算 BBI 多空指数
        """
        ma_cols = []
        for p in self.bbi_periods:
            col_name = f'ma{p}'
            df[col_name] = df['close'].rolling(window=p).mean()
            ma_cols.append(col_name)
        
        # BBI = 所有 MA 的平均值
        df['bbi'] = df[ma_cols].mean(axis=1)
        
        # 填充初始空值（使用 bfill 适配新版 Pandas）
        df['bbi'] = df['bbi'].bfill()
        
        # 删除中间计算的 MA 列，保持 DataFrame 简洁（可选）
        # df.drop(columns=ma_cols, inplace=True)
        return df

    def calculate_kdj(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        使用配置参数计算 KDJ 指标
        """
        n, m1, m2 = self.kdj_n, self.kdj_m1, self.kdj_m2
        
        low_list = df['low'].rolling(window=n).min()
        high_list = df['high'].rolling(window=n).max()
        
        # 处理最高价和最低价相等的情况，防止除以0
        rsv = (df['close'] - low_list) / (high_list - low_list).replace(0, np.nan) * 100
        rsv = rsv.fillna(0)
        
        df['k'] = rsv.ewm(com=m1-1, adjust=False).mean()
        df['d'] = df['k'].ewm(com=m2-1, adjust=False).mean()
        df['j'] = 3 * df['k'] - 2 * df['d']
        
        return df

    def calculate_vol_status(self, df: pd.DataFrame, window=20) -> pd.DataFrame:
        """
        计算缩量特征：当前成交量 vs 20日内最高成交量
        """
        df['vol_max_20'] = df['volume'].rolling(window=window).max()
        df['vol_ratio'] = df['volume'] / df['vol_max_20']
        
        # 使用来自 config 的阈值判定是否缩量
        df['is_low_vol'] = df['vol_ratio'] < self.vol_ratio_limit
        return df

    def prepare_b1_data(self, df: pd.DataFrame) -> pd.DataFrame:
        """一键生成 B1 策略所有预处理数据"""
        if df.empty:
            return df
            
        df = df.copy()
        df = self.calculate_bbi(df)
        df = self.calculate_kdj(df)
        df = self.calculate_vol_status(df)
        
        # 计算价格相对于 BBI 的偏离度
        df['dist_to_bbi'] = (df['close'] - df['bbi']) / df['bbi']
        
        # 计算当日涨跌幅
        df['change_pct'] = df['close'].pct_change() * 100
        
        return df

# === 整合测试模块 ===
if __name__ == "__main__":
    # 模拟数据环境路径
    import sys
    from pathlib import Path
    
    print(">>> 正在执行 DataProcessor (Config 对齐版) 测试...")
    
    # 构造模拟数据
    dates = pd.date_range(end=pd.Timestamp.now(), periods=60)
    np.random.seed(42)
    prices = np.linspace(20, 25, 60) + np.random.randn(60) * 0.5
    
    test_data = pd.DataFrame({
        'date': dates,
        'open': prices - 0.1,
        'high': prices + 0.3,
        'low': prices - 0.3,
        'close': prices,
        'volume': np.random.randint(10000, 100000, 60)
    })
    
    # 模拟一个 B1 信号点 (极度缩量 + 价格回撤)
    test_data.loc[50, 'volume'] = 2000 
    test_data.loc[50, 'close'] = test_data.loc[49, 'close'] * 0.96

    # 初始化处理器 (它会自动加载 config.py 中的内容)
    try:
        processor = DataProcessor()
        processed_df = processor.prepare_b1_data(test_data)
        
        print(f"\n[配置读取测试] BBI周期: {processor.bbi_periods}")
        print(f"[配置读取测试] 缩量阈值: {processor.vol_ratio_limit}")
        
        print("\n[指标计算测试] 最近5行数据:")
        cols = ['date', 'close', 'bbi', 'j', 'vol_ratio', 'is_low_vol']
        print(processed_df[cols].tail())
        
        # 验证信号触发
        if processed_df.loc[50, 'is_low_vol']:
            print(f"\n✅ 成功捕获缩量点: 日期 {processed_df.loc[50, 'date'].date()}, 比例 {processed_df.loc[50, 'vol_ratio']:.2%}")
            
        print("\n✅ 数据处理器测试完成，已成功与 config.py 联动。")
        
    except ImportError:
        print("\n❌ 错误：找不到 config.py，请确保在项目根目录下运行，或将根目录加入 sys.path。")