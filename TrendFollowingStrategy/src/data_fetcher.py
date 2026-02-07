"""
知行超级B1策略 - 数据获取模块
支持 Tushare 和 Akshare 的股票数据获取
"""

import pandas as pd
import numpy as np
import logging
import os
from typing import Optional, Dict, Any
from datetime import datetime, timedelta
from pathlib import Path  # 确保文件顶部导入了 Path

try:
    import tushare as ts
    TUSHARE_AVAILABLE = True
except ImportError:
    TUSHARE_AVAILABLE = False

try:
    import akshare as ak
    AKSHARE_AVAILABLE = True
except ImportError:
    AKSHARE_AVAILABLE = False

from config import get_config, get_instrument_config, get_paths

# 设置日志
log_config = get_config('logging')
logging.basicConfig(
    level=getattr(logging, log_config.get('level', 'INFO')),
    format=log_config.get('format', '%(asctime)s - %(name)s - %(levelname)s - %(message)s')
)
logger = logging.getLogger(__name__)


class DataFetcher:
    """股票数据获取器"""
    
    def __init__(self, data_source: str = 'akshare'):
        """初始化数据获取器
        
        Args:
            data_source: 数据源 ('tushare' 或 'akshare')
        """
        self.data_source = data_source
        self.config = get_config('base')
        
        # Tushare 初始化
        if data_source == 'tushare' and TUSHARE_AVAILABLE:
            token = os.getenv('TUSHARE_TOKEN', '') # 建议从环境变量读取
            ts.set_token(token)
            self.pro = ts.pro_api()
    
    def fetch_data(self, symbol: str, start_date: str, end_date: str) -> Optional[pd.DataFrame]:
        """通用获取入口：根据 source 调用不同接口"""
        if self.data_source == 'tushare':
            return self.fetch_tushare_stock(symbol, start_date, end_date)
        else:
            return self.fetch_akshare_stock(symbol, start_date, end_date)

    def fetch_akshare_stock(self, symbol: str, start_date: str, end_date: str) -> Optional[pd.DataFrame]:
        """通过 Akshare 获取 A 股历史数据"""
        if not AKSHARE_AVAILABLE:
            logger.error("Akshare 未安装")
            return None
        
        try:
            # 格式转换：600549.SH -> 600549
            stock_code = symbol.split('.')[0]
            start_clean = start_date.replace('-', '')
            end_clean = end_date.replace('-', '')
            
            logger.info(f"正在从 Akshare 获取股票 {symbol} 数据...")
            df = ak.stock_zh_a_hist(symbol=stock_code, period="daily", 
                                   start_date=start_clean, end_date=end_clean, 
                                   adjust="qfq") # 使用前复权
            
            # 统一字段名以适配回测引擎
            df = df.rename(columns={
                "日期": "date",
                "开盘": "open",
                "最高": "high",
                "最低": "low",
                "收盘": "close",
                "成交量": "volume",
                "成交额": "amount"
            })
            df['date'] = pd.to_datetime(df['date'])
            return df[['date', 'open', 'high', 'low', 'close', 'volume']]
            
        except Exception as e:
            logger.error(f"Akshare 获取失败: {e}")
            return None

    def fetch_tushare_stock(self, symbol: str, start_date: str, end_date: str) -> Optional[pd.DataFrame]:
        """通过 Tushare 获取 A 股历史数据"""
        if not TUSHARE_AVAILABLE:
            logger.error("Tushare 未安装")
            return None
        
        try:
            start_clean = start_date.replace('-', '')
            end_clean = end_date.replace('-', '')
            
            # 使用 pro_bar 接口获取前复权数据
            df = ts.pro_bar(ts_code=symbol, adj='qfq', 
                            start_date=start_clean, end_date=end_clean)
            
            df = df.rename(columns={'trade_date': 'date', 'vol': 'volume'})
            df['date'] = pd.to_datetime(df['date'])
            # Tushare 返回是倒序的，需要转为正序
            df = df.sort_values('date').reset_index(drop=True)
            return df[['date', 'open', 'high', 'low', 'close', 'volume']]
            
        except Exception as e:
            logger.error(f"Tushare 获取失败: {e}")
            return None


    def save_to_local(self, df: pd.DataFrame, symbol: str) -> str:
        """保存数据到 local 目录"""
        paths = get_paths()
        # 核心修复：强制转换为 Path 对象确保 / 运算符可用
        target_dir = Path(paths['data_dir']) 
        
        # 自动创建目录（防止文件夹不存在报错）
        target_dir.mkdir(parents=True, exist_ok=True)
        
        filename = f"{symbol}_daily.csv"
        filepath = target_dir / filename
        
        df.to_csv(filepath, index=False)
        logger.info(f"数据已保存至: {filepath}")
        return str(filepath)
    

# === 测试模块 ===
def test_data_fetcher():
    print(">>> 测试股票数据获取器...")
    fetcher = DataFetcher('akshare')  # 默认使用 akshare，无需 token
    
    # 获取厦门钨业数据测试
    symbol = '600549.SH'
    df = fetcher.fetch_data(symbol, '2026-01-01', '2026-02-07')
    
    if df is not None and not df.empty:
        print(f"成功获取 {symbol} 数据: {len(df)} 条记录")
        print(df.head())
        fetcher.save_to_local(df, symbol)
    else:
        print("数据获取失败，请检查网络或 API 设置。")

if __name__ == "__main__":
    test_data_fetcher()
