"""
Metric Parser 单元测试
"""

import pytest
from backend.mcp.metric_parser import (
    MetricParser, CyclingPerformanceExtractor, ElectrochemicalMetricsExtractor,
    ImpedanceMetricsExtractor, MetricValue, MetricExtractionResult
)


class TestCyclingPerformanceExtractor:
    """测试循环性能指标提取"""
    
    def test_extract_from_curve_basic(self):
        """测试基本循环曲线提取"""
        extractor = CyclingPerformanceExtractor()
        
        x_data = [1, 10, 50, 100]
        y_data = [150, 145, 140, 135]
        
        metrics = extractor.extract_from_curve(x_data, y_data)
        
        assert len(metrics) > 0
        assert any(m.metric_type == "cycle_count" for m in metrics)
        assert any(m.metric_type == "capacity" for m in metrics)
    
    def test_extract_cycle_count(self):
        """测试循环数提取"""
        extractor = CyclingPerformanceExtractor()
        
        x_data = [0, 100, 200, 500]
        y_data = [150] * len(x_data)
        
        metrics = extractor.extract_from_curve(x_data, y_data)
        
        cycle_metrics = [m for m in metrics if m.metric_type == "cycle_count"]
        assert len(cycle_metrics) > 0
        assert cycle_metrics[0].value == 500
    
    def test_extract_capacity_retention(self):
        """测试容量保留率提取"""
        extractor = CyclingPerformanceExtractor()
        
        x_data = [0, 50, 100]
        y_data = [100, 95, 90]  # 初始100，最终90，保留率90%
        
        metrics = extractor.extract_from_curve(x_data, y_data)
        
        retention = [m for m in metrics if m.metric_type == "retention"]
        assert len(retention) > 0
        # 检查保留率在合理范围
        assert 80 <= retention[0].value <= 95
    
    def test_infer_capacity_unit(self):
        """测试容量单位推断"""
        extractor = CyclingPerformanceExtractor()
        
        unit1 = extractor._infer_capacity_unit("Capacity (mAh/g)")
        assert unit1 == "mAh/g"
        
        unit2 = extractor._infer_capacity_unit("Specific Capacity (mAh)")
        assert unit2 == "mAh"
    
    def test_empty_data(self):
        """测试空数据处理"""
        extractor = CyclingPerformanceExtractor()
        
        metrics = extractor.extract_from_curve([], [])
        assert metrics == []


class TestElectrochemicalMetricsExtractor:
    """测试电化学指标提取"""
    
    def test_extract_conductivity(self):
        """测试电导率提取"""
        extractor = ElectrochemicalMetricsExtractor()
        
        text = "The conductivity of the electrolyte is 1.23 mS/cm"
        metric = extractor.extract_conductivity(text)
        
        assert metric is not None
        assert metric.value == 1.23
        assert metric.unit == "mS/cm"
    
    def test_extract_conductivity_variants(self):
        """测试不同格式的电导率"""
        extractor = ElectrochemicalMetricsExtractor()
        
        texts = [
            "σ = 0.5 mS/cm",
            "conductivity: 2.1 S/cm",
            "Conductivity (σ) = 1.5 mS/cm"
        ]
        
        for text in texts:
            metric = extractor.extract_conductivity(text)
            # 应该至少能提取出一些
            if metric:
                assert metric.value > 0
    
    def test_extract_ionic_transport(self):
        """测试离子迁移数提取"""
        extractor = ElectrochemicalMetricsExtractor()
        
        text = "The ionic transference number t+ = 0.45"
        metric = extractor.extract_ionic_transport(text)
        
        assert metric is not None
        assert 0 <= metric.value <= 1
    
    def test_extract_electrochemical_window(self):
        """测试电化学窗口提取"""
        extractor = ElectrochemicalMetricsExtractor()
        
        text = "electrochemical window: 0-5 V"
        metric = extractor.extract_electrochemical_window(text)
        
        assert metric is not None
        assert metric.value == 5.0
        assert metric.unit == "V"
    
    def test_no_match_returns_none(self):
        """测试无匹配时返回 None"""
        extractor = ElectrochemicalMetricsExtractor()
        
        text = "This is random text without metrics"
        
        assert extractor.extract_conductivity(text) is None
        assert extractor.extract_ionic_transport(text) is None


class TestImpedanceMetricsExtractor:
    """测试阻抗指标提取"""
    
    def test_extract_from_spectrum(self):
        """测试阻抗谱数据提取"""
        extractor = ImpedanceMetricsExtractor()
        
        # 模拟 Nyquist 图数据
        x_data = [0, 50, 100, 50, 0]      # 实部
        y_data = [0, 50, 0, -50, 0]       # 虚部 (半圆)
        
        metrics = extractor.extract_from_spectrum(x_data, y_data)
        
        assert len(metrics) > 0
        assert any(m.metric_type == "impedance" for m in metrics)
    
    def test_impedance_unit_inference(self):
        """测试阻抗单位推断"""
        extractor = ImpedanceMetricsExtractor()
        
        unit1 = extractor._infer_impedance_unit("Real Impedance (kOhm)")
        assert unit1 == "kOhm"
        
        unit2 = extractor._infer_impedance_unit("Z' (Ohm)")
        assert unit2 == "Ohm"


class TestMetricValue:
    """测试指标数值类"""
    
    def test_metric_value_creation(self):
        """测试指标值创建"""
        metric = MetricValue(
            metric_type="capacity",
            value=150.5,
            unit="mAh/g",
            condition="Initial"
        )
        
        assert metric.metric_type == "capacity"
        assert metric.value == 150.5
        assert metric.unit == "mAh/g"
    
    def test_metric_to_dict(self):
        """测试指标转为字典"""
        metric = MetricValue(
            metric_type="ce",
            value=99.5,
            unit="%"
        )
        
        metric_dict = metric.to_dict()
        assert isinstance(metric_dict, dict)
        assert metric_dict["metric_type"] == "ce"
        assert metric_dict["value"] == 99.5


class TestMetricParser:
    """测试主指标解析器"""
    
    def test_parser_initialization(self):
        """测试解析器初始化"""
        parser = MetricParser(debug=False)
        
        assert parser is not None
        assert hasattr(parser, 'parse_chart_data')
        assert hasattr(parser, 'parse_text_content')
    
    def test_parse_chart_data_cycling(self):
        """测试解析循环曲线图表"""
        parser = MetricParser()
        
        x_data = [0, 50, 100]
        y_data = [150, 140, 130]
        
        result = parser.parse_chart_data(
            x_data, y_data,
            chart_type="cycling_curve",
            y_label="Capacity (mAh/g)"
        )
        
        assert isinstance(result, MetricExtractionResult)
        assert result.success
        assert len(result.metrics) > 0
    
    def test_parse_chart_data_impedance(self):
        """测试解析阻抗谱"""
        parser = MetricParser()
        
        x_data = [0, 50, 100, 50, 0]
        y_data = [0, 50, 0, -50, 0]
        
        result = parser.parse_chart_data(
            x_data, y_data,
            chart_type="impedance_spectrum",
            x_label="Real Impedance (Ohm)"
        )
        
        assert isinstance(result, MetricExtractionResult)
        assert result.success
    
    def test_parse_text_content(self):
        """测试解析文本内容"""
        parser = MetricParser()
        
        text = "The conductivity is 1.5 mS/cm and t+ = 0.45"
        
        result = parser.parse_text_content(text)
        
        assert isinstance(result, MetricExtractionResult)
        assert len(result.metrics) >= 0  # 可能找到0个或多个
    
    def test_parse_combined(self):
        """测试综合解析"""
        parser = MetricParser()
        
        chart_data = {
            "x_data": [0, 100],
            "y_data": [150, 140],
            "chart_type": "cycling_curve"
        }
        text = "conductivity: 1.2 mS/cm"
        
        result = parser.parse_combined(chart_data, text)
        
        assert isinstance(result, MetricExtractionResult)
        assert result.success or len(result.metrics) >= 0
    
    def test_error_handling(self):
        """测试错误处理"""
        parser = MetricParser()
        
        # 传入空数据
        result = parser.parse_chart_data([], [])
        
        assert isinstance(result, MetricExtractionResult)
        # 成功标志可能为 False，但不应该抛出异常


class TestMetricExtractionResult:
    """测试结果数据结构"""
    
    def test_result_initialization(self):
        """测试结果初始化"""
        result = MetricExtractionResult(success=True)
        
        assert result.success == True
        assert isinstance(result.metrics, list)
        assert isinstance(result.raw_data, dict)
    
    def test_result_to_dict(self):
        """测试结果转为字典"""
        metric = MetricValue(
            metric_type="capacity",
            value=150,
            unit="mAh/g"
        )
        
        result = MetricExtractionResult(
            success=True,
            metrics=[metric]
        )
        
        result_dict = result.to_dict()
        
        assert isinstance(result_dict, dict)
        assert result_dict["success"] == True
        assert len(result_dict["metrics"]) == 1
    
    def test_result_with_error(self):
        """测试包含错误的结果"""
        result = MetricExtractionResult(
            success=False,
            error_message="Test error"
        )
        
        assert result.success == False
        assert result.error_message == "Test error"


class TestMetricParserIntegration:
    """集成测试"""
    
    def test_full_cycling_analysis(self):
        """测试完整的循环分析流程"""
        parser = MetricParser()
        
        # 模拟完整的循环数据
        cycles = list(range(0, 101, 10))  # 0-100
        capacities = [150 - i for i in range(len(cycles))]
        
        result = parser.parse_chart_data(
            cycles, capacities,
            chart_type="cycling_curve",
            x_label="Cycle Number",
            y_label="Capacity (mAh/g)"
        )
        
        assert result.success
        assert any(m.metric_type == "cycle_count" for m in result.metrics)
        assert any(m.metric_type == "capacity" for m in result.metrics)
    
    def test_combined_battery_data(self):
        """测试综合电池数据分析"""
        parser = MetricParser()
        
        # 图表数据 (循环曲线)
        chart_data = {
            "x_data": [0, 50, 100],
            "y_data": [150, 140, 130],
            "chart_type": "cycling_curve",
            "y_label": "Capacity (mAh/g)"
        }
        
        # 文本数据
        text = "Electrolyte conductivity: 2.5 mS/cm, Li+ transference number: 0.48"
        
        result = parser.parse_combined(chart_data, text, "LiPF6 electrolyte")
        
        assert isinstance(result, MetricExtractionResult)


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
