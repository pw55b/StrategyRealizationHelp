import os
from pathlib import Path

# ==========================================
# 1. 基础回测配置 (BASE_CONFIG)
# ==========================================
BASE_CONFIG = {
    'initial_capital': 100000.0,
    'commission_rate': 0.0003,      # 万三佣金
    'tax_rate': 0.001,              # 股票印花税 (卖出时1‰)
    'slippage': 0.01,               # 滑点
    'print_log': True,              # 是否打印回测日志
    'data_source': 'local',         # 数据来源: local/tushare/akshare
    'risk_free_rate': 0.03,         # 夏普比率计算用的无风险利率
}

# ==========================================
# 2. 交易品种配置 (INSTRUMENT_SETTINGS)
# ==========================================
INSTRUMENT_SETTINGS = {
    'DEFAULT': {
        'symbol': 'Generic',
        'contract_multiplier': 100.0,  # 股票每手100股
        'margin_rate': 1.0,            # 股票全额交易
        'tick_size': 0.01,
        'price_limit': 0.10,           # 涨跌停限制
    },
    '600549.SH': {
        'symbol': '厦门钨业',
        'contract_multiplier': 100.0,
        'margin_rate': 1.0,
        'tick_size': 0.01,
        'price_limit': 0.10,
    }
}

# ==========================================
# 3. K线合成配置 (RESAMPLE_CONFIG)
# ==========================================
# 虽然 B1 策略推荐使用原始日线，但保留此接口以防你做多周期测试
RESAMPLE_CONFIG = {
    'enabled': False,               # B1 策略默认关闭2日合成
    'target_period': '2D',
    'agg_func': {
        'open': 'first',
        'high': 'max',
        'low': 'min',
        'close': 'last',
        'volume': 'sum'
    }
}

# ==========================================
# 4. 策略参数配置 (STRATEGY_PARAMS)
# ==========================================
STRATEGY_PARAMS = {
    'bbi_periods': [3, 6, 12, 24],  # BBI核心周期
    'kdj_n': 9,
    'j_threshold': 30,              # B1 入场临界值
    'vol_ratio_limit': 0.416,       # 缩量临界值
    'min_hold_days': 1,             # 最小持仓天数
}

# ==========================================
# 5. 风险管理配置 (RISK_CONFIG)
# ==========================================
RISK_CONFIG = {
    'stop_loss_ticks': 3,           # 只输一根K线：入场K最低价下方N个价位
    'take_profit_pct': 5.0,         # 中长阳判定涨幅
    'max_position_pct': 0.95,       # 单股最大仓位上限
    'bbi_exit_days': 2,             # 连续跌破BBI几天离场
}

# ==========================================
# 6. 性能分析配置 (PERFORMANCE_CONFIG)
# ==========================================
PERFORMANCE_CONFIG = {
    'benchmark': '000300.SH',       # 沪深300作为基准
    'annual_days': 252,             # 交易日计数
    'plot_save_format': 'png',
}

# ==========================================
# 7. 日志配置 (LOGGING_CONFIG)
# ==========================================
LOGGING_CONFIG = {
    'level': 'INFO',
    'format': '%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    'log_to_file': True
}

# ==========================================
# 8. 路径与公共方法 (保持原大框架方法不变)
# ==========================================
def get_paths():
    base_dir = Path(__file__).parent
    paths = {
        'base_dir': base_dir,
        'data_dir': base_dir / "data",
        'results_dir': base_dir / "results",
        'cache_dir': base_dir / "cache",
        'log_dir': base_dir / "logs"
    }
    # 自动创建目录
    for p in paths.values():
        p.mkdir(parents=True, exist_ok=True)
    return paths

def get_config(category='base'):
    """统一配置获取接口"""
    configs = {
        'base': BASE_CONFIG,
        'strategy': STRATEGY_PARAMS,
        'risk': RISK_CONFIG,
        'instruments': INSTRUMENT_SETTINGS,
        'resample': RESAMPLE_CONFIG,
        'performance': PERFORMANCE_CONFIG,
        'logging': LOGGING_CONFIG,
        'paths': get_paths()
    }
    return configs.get(category, BASE_CONFIG)

def get_instrument_config(symbol='600549.SH'):
    """回测引擎调用的核心方法"""
    base = get_config('base')
    risk = get_config('risk')
    # 获取品种特定配置，若无则用默认
    inst = INSTRUMENT_SETTINGS.get(symbol, INSTRUMENT_SETTINGS['DEFAULT'])
    return {**base, **risk, **inst}

if __name__ == "__main__":
    # 测试方法
    print(">>> 检查品种配置...")
    test_inst = get_instrument_config('600549.SH')
    print(f"品种名称: {test_inst['symbol']}, 保证金率: {test_inst['margin_rate']}")
    
    print("\n>>> 检查路径配置...")
    for k, v in get_paths().items():
        print(f"{k}: {v}")