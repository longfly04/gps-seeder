#!/usr/bin/env python3
"""
测试报告生成脚本
运行所有测试并生成详细的测试报告
"""
import os
import sys
import unittest
import time
import json
import csv
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Any, Optional

# 添加项目根目录到Python路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from tests import test_logger
from tests.test_data_generators import create_test_generator


class TestReportGenerator:
    """测试报告生成器"""
    
    def __init__(self, output_dir: str = "test_reports"):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(exist_ok=True)
        
        self.test_results = []
        self.performance_metrics = {}
        self.coverage_info = {}
        self.summary = {}
        
        # 测试统计
        self.total_tests = 0
        self.passed_tests = 0
        self.failed_tests = 0
        self.error_tests = 0
        self.skipped_tests = 0
        
        # 时间统计
        self.start_time = None
        self.end_time = None
    
    def run_all_tests(self, verbose: bool = False) -> Dict[str, Any]:
        """运行所有测试"""
        self.start_time = time.time()
        
        # 定义测试套件
        test_suites = [
            ("数据模型测试", "tests.test_models"),
            ("传感器测试", "tests.test_sensors"),
            ("融合引擎测试", "tests.test_fusion"),
            ("播种规划测试", "tests.test_planning"),
            ("控制模块测试", "tests.test_control"),
            ("通信模块测试", "tests.test_communication"),
            ("工具模块测试", "tests.test_utils"),
            ("集成测试", "tests.test_integration"),
        ]
        
        all_results = {}
        
        for suite_name, module_name in test_suites:
            print(f"\n正在运行 {suite_name}...")
            
            try:
                # 导入测试模块
                module = __import__(module_name, fromlist=[''])
                
                # 加载测试用例
                loader = unittest.TestLoader()
                suite = loader.loadTestsFromModule(module)
                
                # 运行测试
                runner = unittest.TextTestRunner(
                    verbosity=2 if verbose else 1,
                    stream=sys.stdout,
                    buffer=True
                )
                
                result = runner.run(suite)
                
                # 记录结果
                suite_results = self._process_test_result(result, suite_name)
                all_results[suite_name] = suite_results
                
                # 更新总体统计
                self._update_total_stats(suite_results)
                
            except Exception as e:
                print(f"运行 {suite_name} 时出错: {e}")
                all_results[suite_name] = {
                    "error": str(e),
                    "tests_run": 0,
                    "failures": 1,
                    "errors": 1,
                    "skipped": 0,
                    "time": 0.0
                }
                self.failed_tests += 1
        
        self.end_time = time.time()
        
        # 生成综合报告
        self._generate_summary_report(all_results)
        
        return all_results
    
    def _process_test_result(self, result, suite_name: str) -> Dict[str, Any]:
        """处理单个测试结果"""
        suite_info = {
            "suite_name": suite_name,
            "tests_run": result.testsRun,
            "failures": len(result.failures),
            "errors": len(result.errors),
            "skipped": len(result.skipped),
            "time": getattr(result, 'time', 0.0),
            "success_rate": 0.0,
            "failure_details": [],
            "error_details": [],
            "skip_details": []
        }
        
        # 计算成功率
        if result.testsRun > 0:
            success_count = result.testsRun - len(result.failures) - len(result.errors) - len(result.skipped)
            suite_info["success_rate"] = success_count / result.testsRun
        
        # 记录失败详情
        for test, traceback in result.failures:
            suite_info["failure_details"].append({
                "test": str(test),
                "traceback": traceback
            })
        
        # 记录错误详情
        for test, traceback in result.errors:
            suite_info["error_details"].append({
                "test": str(test),
                "traceback": traceback
            })
        
        # 记录跳过详情
        for test, reason in result.skipped:
            suite_info["skip_details"].append({
                "test": str(test),
                "reason": reason
            })
        
        self.test_results.append(suite_info)
        
        return suite_info
    
    def _update_total_stats(self, suite_results: Dict[str, Any]):
        """更新总体统计"""
        self.total_tests += suite_results.get("tests_run", 0)
        self.failed_tests += suite_results.get("failures", 0)
        self.error_tests += suite_results.get("errors", 0)
        self.skipped_tests += suite_results.get("skipped", 0)
        self.passed_tests += (suite_results.get("tests_run", 0) - 
                             suite_results.get("failures", 0) - 
                             suite_results.get("errors", 0) - 
                             suite_results.get("skipped", 0))
    
    def run_performance_tests(self) -> Dict[str, Any]:
        """运行性能测试"""
        print("\n正在运行性能测试...")
        
        performance_results = {}
        
        try:
            # 数据生成性能测试
            generator = create_test_generator()
            
            start_time = time.time()
            gps_data = generator.generate_gps_trajectory("normal_operation", sampling_rate=50.0)
            data_gen_time = time.time() - start_time
            
            performance_results["data_generation"] = {
                "gps_points_per_second": len(gps_data) / data_gen_time,
                "total_points": len(gps_data),
                "generation_time": data_gen_time
            }
            
            # 融合性能测试
            from src.fusion.fusion_engine import FusionEngine, FusionConfig, FusionAlgorithm
            from src.fusion.fusion_engine import SensorData
            
            fusion_config = FusionConfig(
                algorithm=FusionAlgorithm.KALMAN_FILTER,
                dt=0.02,
                output_rate=100.0
            )
            fusion_engine = FusionEngine(fusion_config)
            
            start_time = time.time()
            sensor_data_list = generator.generate_sensor_data_pairs("normal_operation", sampling_rate=50.0)
            
            processed_count = 0
            for sensor_data in sensor_data_list[:100]:  # 限制测试范围
                if fusion_engine.add_sensor_data(sensor_data):
                    processed_count += 1
            
            fusion_time = time.time() - start_time
            
            performance_results["fusion_processing"] = {
                "points_per_second": processed_count / fusion_time,
                "processed_points": processed_count,
                "processing_time": fusion_time
            }
            
            # 脉冲生成性能测试
            from src.control.pulse_generator import PulseGenerator, PulseConfig, PulseMode
            
            pulse_config = PulseConfig(
                pulses_per_revolution=40000,
                wheel_diameter=0.5,
                output_frequency=1000.0,
                mode=PulseMode.DISTANCE_BASED
            )
            pulse_generator = PulseGenerator(pulse_config)
            
            from src.models.fused_state import FusedState
            
            start_time = time.time()
            pulses_generated = 0
            
            for i in range(0, len(sensor_data_list[:50]), 5):  # 每5个点生成一次脉冲
                if i < len(sensor_data_list) and sensor_data_list[i].gnss_data is not None:
                    gnss_data = sensor_data_list[i].gnss_data
                    # 确保gnss_data不为None（类型检查）
                    assert gnss_data is not None
                    fused_state = FusedState(
                        timestamp=gnss_data.timestamp,
                        position=(gnss_data.latitude, 
                                gnss_data.longitude),
                        velocity=(gnss_data.speed, 0.0),
                        heading=gnss_data.heading,
                        confidence=0.9
                    )
                    pulses = pulse_generator.generate_pulses_from_fused_state(fused_state)
                    pulses_generated += len(pulses)
            
            pulse_time = time.time() - start_time
            
            performance_results["pulse_generation"] = {
                "pulses_per_second": pulses_generated / pulse_time,
                "total_pulses": pulses_generated,
                "generation_time": pulse_time
            }
            
            self.performance_metrics = performance_results
            
        except Exception as e:
            print(f"性能测试时出错: {e}")
            performance_results["error"] = str(e)
        
        return performance_results
    
    def generate_html_report(self, test_results: Dict[str, Any]) -> str:
        """生成HTML格式的测试报告"""
        html_content = f"""
<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>GPS播种机系统测试报告</title>
    <style>
        body {{ font-family: 'Microsoft YaHei', Arial, sans-serif; margin: 20px; background-color: #f5f5f5; }}
        .container {{ max-width: 1200px; margin: 0 auto; background-color: white; padding: 20px; border-radius: 8px; box-shadow: 0 2px 10px rgba(0,0,0,0.1); }}
        .header {{ text-align: center; border-bottom: 2px solid #007acc; padding-bottom: 20px; margin-bottom: 30px; }}
        .header h1 {{ color: #007acc; margin: 0; }}
        .summary {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 20px; margin-bottom: 30px; }}
        .stat-card {{ background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); color: white; padding: 20px; border-radius: 8px; text-align: center; }}
        .stat-card h3 {{ margin: 0 0 10px 0; font-size: 1.2em; }}
        .stat-card .number {{ font-size: 2em; font-weight: bold; }}
        .section {{ margin-bottom: 30px; }}
        .section h2 {{ color: #333; border-left: 4px solid #007acc; padding-left: 10px; }}
        .test-suite {{ margin-bottom: 20px; border: 1px solid #ddd; border-radius: 5px; overflow: hidden; }}
        .suite-header {{ background-color: #f8f9fa; padding: 15px; border-bottom: 1px solid #ddd; cursor: pointer; }}
        .suite-header:hover {{ background-color: #e9ecef; }}
        .suite-content {{ display: none; padding: 15px; }}
        .suite-content.show {{ display: block; }}
        .metrics {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(250px, 1fr)); gap: 15px; }}
        .metric {{ background-color: #f8f9fa; padding: 15px; border-radius: 5px; border-left: 4px solid #28a745; }}
        .failure {{ color: #dc3545; }}
        .error {{ color: #fd7e14; }}
        .success {{ color: #28a745; }}
        .skip {{ color: #6c757d; }}
        .progress-bar {{ width: 100%; height: 20px; background-color: #e9ecef; border-radius: 10px; overflow: hidden; }}
        .progress-fill {{ height: 100%; background: linear-gradient(90deg, #28a745, #20c997); transition: width 0.3s ease; }}
        table {{ width: 100%; border-collapse: collapse; margin-top: 10px; }}
        th, td {{ padding: 8px 12px; text-align: left; border-bottom: 1px solid #ddd; }}
        th {{ background-color: #f8f9fa; font-weight: bold; }}
        .timestamp {{ color: #6c757d; font-size: 0.9em; }}
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>GPS播种机系统测试报告</h1>
            <p class="timestamp">生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</p>
        </div>
        
        <div class="summary">
            <div class="stat-card">
                <h3>总测试数</h3>
                <div class="number">{self.total_tests}</div>
            </div>
            <div class="stat-card" style="background: linear-gradient(135deg, #28a745 0%, #20c997 100%);">
                <h3>通过测试</h3>
                <div class="number">{self.passed_tests}</div>
            </div>
            <div class="stat-card" style="background: linear-gradient(135deg, #dc3545 0%, #c82333 100%);">
                <h3>失败测试</h3>
                <div class="number">{self.failed_tests}</div>
            </div>
            <div class="stat-card" style="background: linear-gradient(135deg, #fd7e14 0%, #e96b00 100%);">
                <h3>错误测试</h3>
                <div class="number">{self.error_tests}</div>
            </div>
            <div class="stat-card" style="background: linear-gradient(135deg, #6c757d 0%, #545b62 100%);">
                <h3>跳过测试</h3>
                <div class="number">{self.skipped_tests}</div>
            </div>
            <div class="stat-card" style="background: linear-gradient(135deg, #17a2b8 0%, #138496 100%);">
                <h3>总耗时</h3>
                <div class="number">{(self.end_time - self.start_time if self.end_time and self.start_time else 0):.1f}s</div>
            </div>
        </div>
        
        <div class="section">
            <h2>测试套件详情</h2>
        </div>
"""
        
        # 添加测试套件详情
        for result in self.test_results:
            success_rate = result["success_rate"] * 100
            status_color = "#28a745" if success_rate >= 90 else "#fd7e14" if success_rate >= 70 else "#dc3545"
            
            html_content += f"""
        <div class="test-suite">
            <div class="suite-header" onclick="toggleSuite('{result['suite_name'].replace(' ', '_')}')">
                <h3 style="margin: 0; color: {status_color};">{result['suite_name']}</h3>
                <div class="progress-bar">
                    <div class="progress-fill" style="width: {success_rate}%"></div>
                </div>
                <p style="margin: 5px 0 0 0; font-size: 0.9em; color: #666;">
                    通过率: {success_rate:.1f}% | 
                    测试数: {result['tests_run']} | 
                    失败: {result['failures']} | 
                    错误: {result['errors']} | 
                    跳过: {result['skipped']}
                </p>
            </div>
            <div class="suite-content" id="{result['suite_name'].replace(' ', '_')}">
                <div class="metrics">
                    <div class="metric">
                        <strong>执行时间:</strong> {result.get('time', 0):.3f}s
                    </div>
                    <div class="metric">
                        <strong>成功率:</strong> {success_rate:.1f}%
                    </div>
                    <div class="metric">
                        <strong>测试点:</strong> {result['tests_run']} 个
                    </div>
                </div>
"""
            
            # 添加失败详情
            if result["failure_details"]:
                html_content += "<h4>失败详情:</h4><table><tr><th>测试</th><th>错误信息</th></tr>"
                for failure in result["failure_details"]:
                    html_content += f"<tr><td>{failure['test']}</td><td><pre>{failure['traceback']}</pre></td></tr>"
                html_content += "</table>"
            
            # 添加错误详情
            if result["error_details"]:
                html_content += "<h4>错误详情:</h4><table><tr><th>测试</th><th>错误信息</th></tr>"
                for error in result["error_details"]:
                    html_content += f"<tr><td>{error['test']}</td><td><pre>{error['traceback']}</pre></td></tr>"
                html_content += "</table>"
            
            html_content += """
            </div>
        </div>
"""
        
        # 添加性能指标
        if self.performance_metrics:
            html_content += """
        <div class="section">
            <h2>性能指标</h2>
            <div class="metrics">
"""
            for metric_name, metric_data in self.performance_metrics.items():
                if isinstance(metric_data, dict) and "points_per_second" in metric_data:
                    html_content += f"""
                <div class="metric">
                    <strong>{metric_name.replace('_', ' ').title()}:</strong><br>
                    处理速度: {metric_data['points_per_second']:.1f} 点/秒<br>
                    处理点数: {metric_data['processed_points']} 个<br>
                    耗时: {metric_data['processing_time']:.3f}s
                </div>
"""
            html_content += """
            </div>
        </div>
"""
        
        html_content += """
        <div class="section">
            <h2>测试说明</h2>
            <p>本报告展示了GPS播种机系统的完整测试结果，包括：</p>
            <ul>
                <li><strong>单元测试:</strong> 各模块的功能测试</li>
                <li><strong>集成测试:</strong> 模块间协作测试</li>
                <li><strong>端到端测试:</strong> 完整工作流程测试</li>
                <li><strong>性能测试:</strong> 系统响应速度和稳定性测试</li>
            </ul>
        </div>
    </div>
    
    <script>
        function toggleSuite(suiteId) {
            const content = document.getElementById(suiteId);
            content.classList.toggle('show');
        }
    </script>
</body>
</html>
"""
        
        return html_content
    
    def generate_json_report(self, test_results: Dict[str, Any]) -> Dict[str, Any]:
        """生成JSON格式的测试报告"""
        report = {
            "test_report": {
                "metadata": {
                    "generated_at": datetime.now().isoformat(),
                    "project_name": "GPS播种机系统",
                    "test_duration": self.end_time - self.start_time if self.end_time and self.start_time else 0
                },
                "summary": {
                    "total_tests": self.total_tests,
                    "passed_tests": self.passed_tests,
                    "failed_tests": self.failed_tests,
                    "error_tests": self.error_tests,
                    "skipped_tests": self.skipped_tests,
                    "success_rate": self.passed_tests / max(self.total_tests, 1)
                },
                "test_suites": self.test_results,
                "performance_metrics": self.performance_metrics
            }
        }
        
        return report
    
    def _generate_summary_report(self, test_results: Dict[str, Any]):
        """生成总结报告"""
        self.summary = {
            "total_duration": self.end_time - self.start_time if self.end_time and self.start_time else 0,
            "overall_success_rate": self.passed_tests / max(self.total_tests, 1),
            "test_summary": {
                "total": self.total_tests,
                "passed": self.passed_tests,
                "failed": self.failed_tests,
                "errors": self.error_tests,
                "skipped": self.skipped_tests
            },
            "module_status": {}
        }
        
        # 为每个测试套件确定状态
        for result in self.test_results:
            success_rate = result["success_rate"]
            if success_rate >= 0.95:
                status = "excellent"
            elif success_rate >= 0.80:
                status = "good"
            elif success_rate >= 0.60:
                status = "fair"
            else:
                status = "poor"
            
            self.summary["module_status"][result["suite_name"]] = {
                "status": status,
                "success_rate": success_rate,
                "issues": result["failures"] + result["errors"]
            }
    
    def save_reports(self, test_results: Dict[str, Any]):
        """保存所有格式的报告"""
        # 生成时间戳
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        
        # 保存HTML报告
        html_report = self.generate_html_report(test_results)
        html_file = self.output_dir / f"test_report_{timestamp}.html"
        with open(html_file, 'w', encoding='utf-8') as f:
            f.write(html_report)
        
        # 保存JSON报告
        json_report = self.generate_json_report(test_results)
        json_file = self.output_dir / f"test_report_{timestamp}.json"
        with open(json_file, 'w', encoding='utf-8') as f:
            json.dump(json_report, f, ensure_ascii=False, indent=2)
        
        # 保存CSV报告
        csv_file = self.output_dir / f"test_summary_{timestamp}.csv"
        with open(csv_file, 'w', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            writer.writerow([
                '测试套件', '测试数', '通过数', '失败数', '错误数', '跳过数', 
                '成功率(%)', '执行时间(s)', '状态'
            ])
            
            for result in self.test_results:
                success_rate = result["success_rate"] * 100
                status = "PASS" if success_rate >= 90 else "FAIL"
                writer.writerow([
                    result["suite_name"],
                    result["tests_run"],
                    result["tests_run"] - result["failures"] - result["errors"] - result["skipped"],
                    result["failures"],
                    result["errors"],
                    result["skipped"],
                    f"{success_rate:.1f}",
                    f"{result.get('time', 0):.3f}",
                    status
                ])
        
        # 保存总结报告
        summary_file = self.output_dir / f"summary_{timestamp}.txt"
        with open(summary_file, 'w', encoding='utf-8') as f:
            f.write("GPS播种机系统测试总结报告\n")
            f.write("=" * 50 + "\n\n")
            f.write(f"测试时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
            f.write(f"总耗时: {self.summary['total_duration']:.1f} 秒\n")
            f.write(f"总体成功率: {self.summary['overall_success_rate']:.1%}\n\n")
            
            f.write("测试统计:\n")
            f.write(f"  总测试数: {self.summary['test_summary']['total']}\n")
            f.write(f"  通过测试: {self.summary['test_summary']['passed']}\n")
            f.write(f"  失败测试: {self.summary['test_summary']['failed']}\n")
            f.write(f"  错误测试: {self.summary['test_summary']['errors']}\n")
            f.write(f"  跳过测试: {self.summary['test_summary']['skipped']}\n\n")
            
            f.write("模块状态:\n")
            for module, status in self.summary["module_status"].items():
                f.write(f"  {module}: {status['status']} ({status['success_rate']:.1%})\n")
        
        return {
            "html_report": str(html_file),
            "json_report": str(json_file),
            "csv_report": str(csv_file),
            "summary_report": str(summary_file)
        }


def main():
    """主函数"""
    import argparse
    
    parser = argparse.ArgumentParser(description='GPS播种机系统测试报告生成器')
    parser.add_argument('--output-dir', default='test_reports', help='输出目录')
    parser.add_argument('--verbose', action='store_true', help='详细输出')
    parser.add_argument('--skip-performance', action='store_true', help='跳过性能测试')
    
    args = parser.parse_args()
    
    print("GPS播种机系统测试报告生成器")
    print("=" * 50)
    
    # 创建报告生成器
    generator = TestReportGenerator(args.output_dir)
    
    # 运行测试
    print("\n开始运行测试...")
    test_results = generator.run_all_tests(args.verbose)
    
    # 运行性能测试
    if not args.skip_performance:
        print("\n开始运行性能测试...")
        performance_results = generator.run_performance_tests()
    
    # 生成报告
    print("\n生成测试报告...")
    report_files = generator.save_reports(test_results)
    
    # 打印结果摘要
    print("\n" + "=" * 50)
    print("测试完成!")
    print(f"总测试数: {generator.total_tests}")
    print(f"通过测试: {generator.passed_tests}")
    print(f"失败测试: {generator.failed_tests}")
    print(f"错误测试: {generator.error_tests}")
    print(f"跳过测试: {generator.skipped_tests}")
    print(f"成功率: {generator.passed_tests / max(generator.total_tests, 1):.1%}")
    total_time = generator.end_time - generator.start_time if generator.end_time and generator.start_time else 0
    print(f"总耗时: {total_time:.1f} 秒")
    
    print("\n报告文件:")
    for report_type, file_path in report_files.items():
        print(f"  {report_type}: {file_path}")
    
    # 返回退出码
    if generator.failed_tests > 0 or generator.error_tests > 0:
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())