# GPS播种机系统测试套件

本目录包含了GPS播种机项目的完整测试系统，用于验证各个模块的功能以及输入输出是否符合预期。

## 测试架构

### 测试结构
```
tests/
├── __init__.py                    # 测试框架和基础类
├── test_data_generators.py        # 测试数据生成器
├── test_integration.py            # 集成测试和端到端测试
├── generate_test_report.py        # 测试报告生成器
├── run_tests.py                   # 测试运行脚本
├── README.md                      # 本文件
├── test_models/                   # 数据模型测试
├── test_sensors/                  # 传感器模块测试
├── test_fusion/                   # 多传感器融合测试
├── test_planning/                 # 播种规划测试
├── test_control/                  # 控制模块测试
├── test_communication/            # 通信模块测试
└── test_utils/                    # 工具模块测试
```

### 测试模块

#### 1. 数据模型测试 (`test_models/`)
测试GPSData、EncoderData、FusedState、Plot、SeedPlan等数据模型的正确性：
- 数据有效性验证
- 精度计算
- 距离和方位角计算
- 序列化/反序列化

#### 2. 传感器模块测试 (`test_sensors/`)
测试GNSS接收机、NMEA解析器、编码器读取器等传感器相关功能：
- NMEA语句解析（GGA、RMC、VTG等）
- GPS数据有效性验证
- 校验和验证
- 模拟编码器读取

#### 3. 多传感器融合测试 (`test_fusion/`)
测试卡尔曼滤波器、扩展卡尔曼滤波器、融合引擎等核心算法：
- 状态预测和更新
- 不确定性计算
- 数据融合准确性
- 传感器状态监控

#### 4. 播种规划测试 (`test_planning/`)
测试CSV导入器、路线生成器、规划验证器等规划功能：
- AB线计算
- N型路线生成
- 小区管理
- 播种统计

#### 5. 控制模块测试 (`test_control/`)
测试虚拟脉冲生成器：
- 距离基脉冲生成
- 速度基脉冲生成
- 时间基脉冲生成
- 混合模式脉冲生成

#### 6. 通信模块测试 (`test_communication/`)
测试Modbus通信客户端：
- 连接操作
- 寄存器读写
- 错误处理

#### 7. 工具模块测试 (`test_utils/`)
测试地理工具、数学工具、时间工具：
- Haversine距离计算
- UTM坐标系转换
- 方位角计算
- 多边形面积计算

#### 8. 集成测试 (`test_integration/`)
测试模块间的协作和数据流：
- 传感器到融合的完整数据流
- 融合到脉冲的完整流程
- 规划到执行的完整工作流
- 错误处理和恢复机制

#### 9. 性能测试
验证系统的实时性能：
- 数据处理速度
- 内存使用情况
- 响应时间

## 测试数据生成

### TestScenario类
定义了6种预设测试场景：
- `normal_operation`: 正常作业条件
- `gps_intermittent`: GPS间歇性丢失
- `encoder_failure`: 编码器故障
- `high_speed_operation`: 高速作业
- `irregular_patterns`: 不规则作业模式
- `rapid_turns`: 快速转弯

### TestDataGenerator类
提供以下数据生成功能：
- GPS轨迹生成
- 编码器轨迹生成
- 融合状态生成
- 虚拟脉冲生成
- 播种计划生成

## 运行测试

### 方法1: 使用测试运行脚本（推荐）
```bash
# 运行所有测试并生成报告
python tests/run_tests.py

# 运行特定类型的测试
python tests/run_tests.py --type unit        # 仅单元测试
python tests/run_tests.py --type integration # 仅集成测试
python tests/run_tests.py --type performance # 仅性能测试

# 详细输出
python tests/run_tests.py --verbose

# 指定报告输出目录
python tests/run_tests.py --output-dir my_test_reports
```

### 方法2: 使用测试报告生成器
```bash
# 运行所有测试并生成详细报告
python tests/generate_test_report.py

# 跳过性能测试
python tests/generate_test_report.py --skip-performance

# 指定输出目录
python tests/generate_test_report.py --output-dir custom_reports
```

### 方法3: 使用Python unittest直接运行
```bash
# 运行特定测试模块
python -m unittest tests.test_models
python -m unittest tests.test_sensors
python -m unittest tests.test_fusion
python -m unittest tests.test_planning
python -m unittest tests.test_control
python -m unittest tests.test_communication
python -m unittest tests.test_utils
python -m unittest tests.test_integration

# 运行特定测试类
python -m unittest tests.test_models.GPSDataTestCase
python -m unittest tests.test_sensors.NMEAParserTestCase

# 详细输出
python -m unittest -v tests.test_models
```

## 测试报告

### 报告格式
测试系统会生成多种格式的报告：

1. **HTML报告**: 可视化测试结果，包含图表和统计信息
2. **JSON报告**: 结构化测试数据，便于程序处理
3. **CSV报告**: 表格格式，便于数据分析
4. **文本报告**: 简单的总结信息

### 报告内容
- 测试执行统计（总数、通过、失败、错误、跳过）
- 各测试套件的详细结果
- 性能指标分析
- 失败和错误的详细堆栈跟踪
- 测试覆盖率分析
- 模块健康状态评估

### 报告文件
生成的报告文件会保存在指定的输出目录中，文件名包含时间戳：
- `test_report_YYYYMMDD_HHMMSS.html`
- `test_report_YYYYMMDD_HHMMSS.json`
- `test_summary_YYYYMMDD_HHMMSS.csv`
- `summary_YYYYMMDD_HHMMSS.txt`

## 测试最佳实践

### 1. 编写新测试用例
当添加新功能或修改现有代码时：
1. 在相应的测试模块中添加测试用例
2. 确保测试覆盖正常流程和异常情况
3. 使用模拟数据而不是真实数据
4. 为测试添加适当的文档字符串

### 2. 性能测试
- 定期运行性能测试以确保系统响应性
- 关注数据处理速度和内存使用情况
- 在不同硬件配置上测试性能

### 3. 错误处理测试
- 测试各种异常情况（GPS丢失、传感器故障等）
- 验证系统的容错和恢复能力
- 确保在异常情况下系统行为符合预期

### 4. 集成测试
- 测试模块间的协作
- 验证端到端的工作流程
- 确保数据在模块间正确传递

## 故障排除

### 常见问题

#### 1. 导入错误
如果遇到模块导入错误，请确保：
- 在项目根目录运行测试
- PYTHONPATH包含项目根目录
- 所有依赖模块都已安装

#### 2. 测试数据问题
如果测试失败，可能是：
- 测试数据生成有问题
- 模拟参数设置不正确
- 期望值计算错误

#### 3. 性能测试超时
如果性能测试超时：
- 检查系统资源使用情况
- 减少测试数据量
- 优化测试算法

### 调试技巧
- 使用`--verbose`参数获取详细输出
- 查看测试报告中的错误堆栈跟踪
- 使用IDE的调试功能逐步执行测试
- 检查日志输出获取更多信息

## 持续集成

可以将测试系统集成到CI/CD流程中：

```bash
# 在CI环境中运行测试
python tests/run_tests.py --type all --output-dir ci_reports

# 检查退出码判断测试是否通过
if [ $? -eq 0 ]; then
    echo "所有测试通过"
else
    echo "有测试失败"
fi
```

## 贡献指南

### 添加新测试
1. 在适当的测试模块中创建新的测试类
2. 继承`BaseTestCase`类
3. 使用`MockDataGenerator`生成测试数据
4. 添加适当的断言和错误检查

### 改进测试覆盖率
1. 识别未测试的代码路径
2. 添加边界条件测试
3. 添加异常处理测试
4. 确保所有公共接口都有测试

### 优化性能测试
1. 添加新的性能指标
2. 优化数据生成算法
3. 提供更详细的性能分析
4. 添加性能回归检测

## 联系信息

如有测试相关问题，请参考：
- 项目设计文档：`docs/架构设计.md`、`docs/需求文档.md`
- 源代码注释和文档字符串
- 测试报告中的详细错误信息