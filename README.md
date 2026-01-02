# GPS播种机系统运行指南

## 项目概述

本项目是一个基于多传感器融合定位的智能GPS播种机控制系统，集成了开机自检功能，确保系统启动时的可靠性和安全性。

## 系统运行方式

### 1. 入口函数

项目的运行入口有以下几个：

#### 主要入口文件：
- **`main.py`** - 完整的主程序入口
- **`run.py`** - 简化的运行脚本

#### 启动方式：

```bash
# 方式1: 直接运行主程序
python3 main.py

# 方式2: 使用运行脚本
python3 run.py

# 方式3: 带参数启动
python3 main.py --config config/custom.yaml --skip-check --debug
```

### 2. 命令行参数

- `--config, -c`: 指定配置文件路径
- `--skip-check, -s`: 跳过开机自检
- `--console`: 强制使用控制台模式
- `--debug, -d`: 启用调试模式

### 3. 运行模式

系统支持两种运行模式：

#### 图形界面模式
- 自动检测并启动GUI界面
- 提供可视化操作界面
- 实时显示系统状态

#### 控制台模式
- 基于命令行的交互界面
- 提供系统状态查询和控制功能
- 适合无图形环境的部署

## 开机自检模块

### 功能概述

开机自检模块（`StartupChecker`）在系统启动时自动执行全面的硬件和软件检查，确保系统可以正常运行。

### 检查项目

1. **系统环境检查**
   - Python版本兼容性
   - 操作系统支持性
   - 内存和磁盘空间

2. **配置文件检查**
   - 配置格式和内容验证
   - 关键参数合理性检查

3. **目录结构检查**
   - 必需目录存在性
   - 目录访问权限

4. **依赖库检查**
   - 必需Python模块检测
   - 可选模块可用性评估

5. **硬件接口检查**
   - GPS串口连接状态
   - 编码器串口连接状态
   - Modbus通信接口

6. **传感器连接检查**
   - 各传感器连接状态
   - 数据通信测试

7. **通信接口检查**
   - 网络连接状态
   - 远程通信能力

8. **性能基准检查**
   - CPU性能测试
   - 内存操作性能
   - 磁盘读写性能

### 自检报告

自检完成后会生成详细的报告，包括：
- 每项检查的详细结果
- 系统性能指标
- 发现的问题和建议
- 完整的技术规格信息

### 使用示例

```python
from src.core.config import init_config
from src.core.startup_check import StartupChecker

# 初始化配置
config = init_config()

# 创建自检器
checker = StartupChecker(config)

# 执行完整自检
if checker.perform_full_check():
    print("系统自检通过，可以正常启动")
else:
    print("系统自检失败，请检查问题")
    print(checker.get_report())
```

## 系统架构

```
GPS播种机系统
├── main.py              # 主程序入口
├── run.py               # 运行脚本
├── src/
│   ├── core/
│   │   ├── config.py           # 配置管理
│   │   ├── constants.py        # 常量定义
│   │   ├── exceptions.py       # 异常处理
│   │   ├── startup_check.py    # 开机自检模块 ⭐
│   │   └── system_manager.py   # 系统管理器
│   ├── ui/
│   │   └── main_window.py      # 图形界面
│   ├── sensors/                # 传感器模块
│   ├── fusion/                 # 数据融合模块
│   ├── control/                # 控制模块
│   └── communication/          # 通信模块
└── test_startup_check.py       # 自检测试脚本
```

## 配置说明

### 默认配置文件

系统会自动创建默认配置文件：`config/default_config.yaml`

### 关键配置项

```yaml
# GPS配置
gps:
  port: "/dev/ttyUSB0"
  baudrate: 115200
  timeout: 5.0

# 编码器配置
encoder:
  port: "/dev/ttyUSB1"
  pulses_per_revolution: 40000

# 融合算法配置
fusion:
  method: "kalman"  # kalman, ekf, simple

# 播种参数配置
seeding:
  default_plot_length: 5.0
  default_seed_density: 25
```

## 故障排除

### 常见问题

1. **串口连接失败**
   - 检查设备是否正确连接
   - 确认端口权限设置
   - 验证波特率配置

2. **自检失败**
   - 查看详细的自检报告
   - 检查依赖模块安装
   - 确认配置文件正确性

3. **图形界面启动失败**
   - 系统会自动回退到控制台模式
   - 检查tkinter模块是否安装

### 日志文件

系统运行日志保存在：`data/logs/system.log`

### 自检报告

开机自检报告保存在：`data/logs/startup_check_report.txt`

## 开发与测试

### 运行自检测试

```bash
# 运行完整自检测试
python3 test_startup_check.py --full

# 测试各个检查功能
python3 test_startup_check.py --individual

# 测试报告生成
python3 test_startup_check.py --report
```

### 运行项目测试

```bash
# 运行所有测试
python3 tests/run_tests.py

# 运行特定类型测试
python3 tests/run_tests.py --type unit
python3 tests/run_tests.py --type integration
python3 tests/run_tests.py --type performance
```

## 许可证

本项目采用开源许可证，详见LICENSE文件。

## 联系方式

如有问题或建议，请联系开发团队。

---

**系统版本**: v1.0.0  
**最后更新**: 2026-01-02  
**维护状态**: 活跃开发中