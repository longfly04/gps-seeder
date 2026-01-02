#!/usr/bin/env python3
"""
GPS NMEA解析器测试脚本
测试从文件读取NMEA数据并验证解析效果
"""

import sys
import os
import time
from datetime import datetime
from typing import List, Dict, Any, Optional
import json

# 添加项目根目录到路径
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from src.sensors.nmea_parser import NMEAParser
from src.models.gps_data import GPSData, GPSQuality, RTKStatus


class NMEATestSuite:
    """NMEA测试套件"""
    
    def __init__(self, data_file_path: str):
        """
        初始化测试套件
        
        Args:
            data_file_path: NMEA数据文件路径
        """
        self.data_file_path = data_file_path
        self.parser = NMEAParser()
        self.results = {
            "test_summary": {},
            "parsing_results": [],
            "statistics": {},
            "errors": [],
            "performance_metrics": {}
        }
    
    def run_tests(self) -> Dict[str, Any]:
        """
        运行所有测试
        
        Returns:
            测试结果字典
        """
        print("开始GPS NMEA解析器测试...")
        print(f"数据文件: {self.data_file_path}")
        print("=" * 50)
        
        # 读取测试数据
        nmea_sentences = self._read_nmea_file()
        if not nmea_sentences:
            print("错误: 无法读取NMEA数据文件")
            return self.results
        
        print(f"读取到 {len(nmea_sentences)} 条NMEA语句")
        
        # 逐行解析测试
        start_time = time.time()
        for i, sentence in enumerate(nmea_sentences):
            if sentence.strip():  # 跳过空行
                result = self._parse_sentence(sentence.strip(), i + 1)
                self.results["parsing_results"].append(result)
        
        parse_time = time.time() - start_time
        
        # 生成统计信息
        self._generate_statistics()
        self._generate_performance_metrics(parse_time)
        
        # 生成测试摘要
        self._generate_test_summary()
        
        return self.results
    
    def _read_nmea_file(self) -> List[str]:
        """
        读取NMEA数据文件
        
        Returns:
            NMEA语句列表
        """
        try:
            with open(self.data_file_path, 'r', encoding='utf-8') as f:
                return f.readlines()
        except Exception as e:
            self.results["errors"].append(f"读取文件失败: {str(e)}")
            return []
    
    def _parse_sentence(self, sentence: str, line_number: int) -> Dict[str, Any]:
        """
        解析单条NMEA语句
        
        Args:
            sentence: NMEA语句
            line_number: 行号
            
        Returns:
            解析结果字典
        """
        result = {
            "line_number": line_number,
            "sentence": sentence,
            "success": False,
            "gps_data": None,
            "error": None,
            "parse_time": 0.0
        }
        
        start_time = time.time()
        
        try:
            gps_data = self.parser.parse(sentence)
            parse_time = time.time() - start_time
            
            result["parse_time"] = parse_time
            result["success"] = gps_data is not None
            
            if gps_data:
                result["gps_data"] = {
                    "timestamp": gps_data.timestamp.isoformat(),
                    "latitude": gps_data.latitude,
                    "longitude": gps_data.longitude,
                    "altitude": gps_data.altitude,
                    "speed": gps_data.speed,
                    "heading": gps_data.heading,
                    "quality": gps_data.quality.name,
                    "satellite_count": gps_data.satellite_count,
                    "rtk_status": gps_data.rtk_status.name,
                    "hdop": gps_data.hdop,
                    "vdop": gps_data.vdop,
                    "pdop": gps_data.pdop,
                    "is_valid": gps_data.is_valid,
                    "is_rtk_fixed": gps_data.is_rtk_fixed,
                    "has_rtk_solution": gps_data.has_rtk_solution,
                    "accuracy_horizontal": gps_data.accuracy_horizontal,
                    "accuracy_vertical": gps_data.accuracy_vertical
                }
                
                # 打印解析成功的语句
                print(f"行 {line_number:2d}: ✓ {sentence[:50]}...")
                
                # 打印关键数据
                if gps_data.is_valid:
                    print(f"         位置: {gps_data.latitude:.6f}°, {gps_data.longitude:.6f}°")
                    print(f"         质量: {gps_data.quality.name}, 卫星数: {gps_data.satellite_count}")
                    if gps_data.speed > 0:
                        print(f"         速度: {gps_data.speed:.2f} m/s, 航向: {gps_data.heading:.1f}°")
                
            else:
                print(f"行 {line_number:2d}: ✗ {sentence[:50]}...")
                
        except Exception as e:
            parse_time = time.time() - start_time
            result["parse_time"] = parse_time
            result["error"] = str(e)
            print(f"行 {line_number:2d}: ✗ 解析错误: {str(e)}")
        
        return result
    
    def _generate_statistics(self) -> None:
        """生成统计信息"""
        results = self.results["parsing_results"]
        
        total_sentences = len(results)
        successful_parses = sum(1 for r in results if r["success"])
        failed_parses = total_sentences - successful_parses
        
        # 按语句类型统计
        sentence_types = {}
        for result in results:
            sentence = result["sentence"]
            if sentence.startswith('$GPGGA') or sentence.startswith('$GNGGA'):
                sentence_types["GGA"] = sentence_types.get("GGA", 0) + 1
            elif sentence.startswith('$GPRMC') or sentence.startswith('$GNRMC'):
                sentence_types["RMC"] = sentence_types.get("RMC", 0) + 1
            elif sentence.startswith('$GPVTG') or sentence.startswith('$GNVTG'):
                sentence_types["VTG"] = sentence_types.get("VTG", 0) + 1
            elif sentence.startswith('$GPGSA') or sentence.startswith('$GNGSA'):
                sentence_types["GSA"] = sentence_types.get("GSA", 0) + 1
            elif sentence.startswith('$GPGSV') or sentence.startswith('$GNGSV'):
                sentence_types["GSV"] = sentence_types.get("GSV", 0) + 1
            else:
                sentence_types["OTHER"] = sentence_types.get("OTHER", 0) + 1
        
        # 解析器统计信息
        parser_stats = self.parser.message_counts
        
        # 有效的GPS数据统计
        valid_gps_count = 0
        rtk_fixed_count = 0
        quality_distribution = {}
        
        for result in results:
            if result["success"] and result["gps_data"]:
                gps_data = result["gps_data"]
                if gps_data["is_valid"]:
                    valid_gps_count += 1
                    
                if gps_data["is_rtk_fixed"]:
                    rtk_fixed_count += 1
                
                quality_name = gps_data["quality"]
                quality_distribution[quality_name] = quality_distribution.get(quality_name, 0) + 1
        
        self.results["statistics"] = {
            "total_sentences": total_sentences,
            "successful_parses": successful_parses,
            "failed_parses": failed_parses,
            "success_rate": successful_parses / total_sentences if total_sentences > 0 else 0,
            "sentence_types": sentence_types,
            "parser_stats": parser_stats,
            "valid_gps_count": valid_gps_count,
            "rtk_fixed_count": rtk_fixed_count,
            "quality_distribution": quality_distribution
        }
    
    def _generate_performance_metrics(self, total_parse_time: float) -> None:
        """生成性能指标"""
        results = self.results["parsing_results"]
        
        parse_times = [r["parse_time"] for r in results if r["success"]]
        
        if parse_times:
            self.results["performance_metrics"] = {
                "total_parse_time": total_parse_time,
                "average_parse_time": sum(parse_times) / len(parse_times),
                "min_parse_time": min(parse_times),
                "max_parse_time": max(parse_times),
                "sentences_per_second": len(results) / total_parse_time if total_parse_time > 0 else 0
            }
        else:
            self.results["performance_metrics"] = {
                "total_parse_time": total_parse_time,
                "average_parse_time": 0,
                "min_parse_time": 0,
                "max_parse_time": 0,
                "sentences_per_second": 0
            }
    
    def _generate_test_summary(self) -> None:
        """生成测试摘要"""
        stats = self.results["statistics"]
        performance = self.results["performance_metrics"]
        
        self.results["test_summary"] = {
            "test_date": datetime.now().isoformat(),
            "data_file": self.data_file_path,
            "total_sentences": stats["total_sentences"],
            "success_rate": f"{stats['success_rate']*100:.2f}%",
            "valid_gps_data": stats["valid_gps_count"],
            "rtk_fixed_solutions": stats["rtk_fixed_count"],
            "average_parse_time": f"{performance['average_parse_time']*1000:.2f} ms",
            "throughput": f"{performance['sentences_per_second']:.2f} 句/秒"
        }
    
    def print_summary(self) -> None:
        """打印测试摘要"""
        print("\n" + "=" * 50)
        print("测试摘要")
        print("=" * 50)
        
        summary = self.results["test_summary"]
        stats = self.results["statistics"]
        
        print(f"测试日期: {summary['test_date']}")
        print(f"数据文件: {summary['data_file']}")
        print(f"总语句数: {summary['total_sentences']}")
        print(f"解析成功率: {summary['success_rate']}")
        print(f"有效GPS数据: {summary['valid_gps_data']} 条")
        print(f"RTK固定解: {summary['rtk_fixed_solutions']} 条")
        print(f"平均解析时间: {summary['average_parse_time']}")
        print(f"处理吞吐量: {summary['throughput']}")
        
        print(f"\n语句类型分布:")
        for sentence_type, count in stats["sentence_types"].items():
            print(f"  {sentence_type}: {count} 条")
        
        print(f"\n定位质量分布:")
        for quality, count in stats["quality_distribution"].items():
            print(f"  {quality}: {count} 条")
    
    def save_results(self, output_file: Optional[str] = None) -> None:
        """
        保存测试结果到文件
        
        Args:
            output_file: 输出文件路径，如果为None则自动生成
        """
        if output_file is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            output_file = f"test_reports/nmea_test_report_{timestamp}.json"
        
        # 确保目录存在
        os.makedirs(os.path.dirname(output_file), exist_ok=True)
        
        try:
            with open(output_file, 'w', encoding='utf-8') as f:
                json.dump(self.results, f, indent=2, ensure_ascii=False)
            print(f"\n测试结果已保存到: {output_file}")
        except Exception as e:
            print(f"保存结果失败: {str(e)}")


def main():
    """主函数"""
    # 数据文件路径
    data_file = "data/test_nmea_data.txt"
    
    # 创建测试套件
    test_suite = NMEATestSuite(data_file)
    
    # 运行测试
    results = test_suite.run_tests()
    
    # 打印摘要
    test_suite.print_summary()
    
    # 保存结果
    test_suite.save_results()
    
    print("\n测试完成!")


if __name__ == "__main__":
    main()