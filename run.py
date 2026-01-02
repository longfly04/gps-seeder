#!/usr/bin/env python3
"""
GPS播种机系统运行脚本
这是系统的主要启动入口
"""
import sys
import os
from pathlib import Path

# 添加项目根目录到Python路径
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

if __name__ == '__main__':
    # 导入并运行主程序
    from main import main
    
    # 运行主程序
    sys.exit(main())