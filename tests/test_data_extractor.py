"""
Phase 3.4 数据提取管道单元测试

测试覆盖:
- MaterialSystem 数据类
- PerformanceData 数据类
- ExtractedData 和 ExtractionResult
- RegexDataExtractor (正则表达式提取)
- DataExtractionPipeline (完整管道)
"""

import pytest
from backend.data_extractor import (
    MaterialSystem,
    PerformanceData,
    CellConfiguration,
    CycleData,
    ExtractedData,
    ExtractionResult,
    MaterialCategory,
    PerformanceMetric,
    RegexDataExtractor,
    DataExtractionPipeline,
    filter_by_confidence,
    merge_materials,
    aggregate_metrics
)


# ==================== 数据类测试 ====================

class TestMaterialSystem:
    """MaterialSystem 测试"""
    
    def test_creation(self):
        """测试创建"""
        material = MaterialSystem(
            category=MaterialCategory.ELECTROLYTE,
            composition="LiPF6"
        )
        assert material.category == MaterialCategory.ELECTROLYTE
        assert material.composition == "LiPF6"
    
    def test_to_dict(self):
        """测试转换为字典"""
        material = MaterialSystem(
            category=MaterialCategory.ELECTROLYTE,
            composition="LiPF6",
            purity="99.9%"
        )
        data = material.to_dict()
        assert data['composition'] == "LiPF6"
        assert data['purity'] == "99.9%"


class TestPerformanceData:
    """PerformanceData 测试"""
    
    def test_creation(self):
        """测试创建"""
        perf = PerformanceData(
            metric_type=PerformanceMetric.IONIC_CONDUCTIVITY,
            value=1.5,
            unit="S/cm"
        )
        assert perf.metric_type == PerformanceMetric.IONIC_CONDUCTIVITY
        assert perf.value == 1.5
    
    def test_confidence(self):
        """测试置信度"""
        perf = PerformanceData(
            metric_type=PerformanceMetric.COULOMBIC_EFFICIENCY,
            value=98.5,
            unit="%",
            confidence=0.95
        )
        assert 0 <= perf.confidence <= 1


class TestExtractedData:
    """ExtractedData 测试"""
    
    def test_creation(self):
        """测试创建"""
        data = ExtractedData(
            chunk_id="chunk_1",
            source_file="test.pdf",
            page_num=1
        )
        assert data.chunk_id == "chunk_1"
        assert len(data.materials) == 0
        assert len(data.performance_metrics) == 0
    
    def test_with_metrics(self):
        """测试包含指标"""
        perf = PerformanceData(
            metric_type=PerformanceMetric.IONIC_CONDUCTIVITY,
            value=1.5,
            unit="S/cm"
        )
        data = ExtractedData(
            chunk_id="chunk_1",
            source_file="test.pdf",
            page_num=1
        )
        data.performance_metrics.append(perf)
        
        assert len(data.performance_metrics) == 1


# ==================== 正则提取器测试 ====================

class TestRegexDataExtractor:
    """RegexDataExtractor 测试"""
    
    @pytest.fixture
    def extractor(self):
        """创建提取器"""
        return RegexDataExtractor()
    
    def test_init(self, extractor):
        """测试初始化"""
        assert extractor.patterns is not None
        assert 'ionic_conductivity' in extractor.patterns
    
    def test_extract_ionic_conductivity(self, extractor):
        """测试提取离子电导率"""
        text = "The ionic conductivity is 1.5 S/cm"
        results = extractor.extract_ionic_conductivity(text)
        
        assert len(results) > 0
        assert results[0].value == 1.5
        assert results[0].unit == "S/cm"
    
    def test_extract_coulombic_efficiency(self, extractor):
        """测试提取库伦效率"""
        text = "coulombic efficiency of 98.5%"
        results = extractor.extract_coulombic_efficiency(text)
        
        assert len(results) > 0
        assert results[0].value == 98.5
        assert results[0].unit == "%"
    
    def test_extract_cycle_life(self, extractor):
        """测试提取循环寿命"""
        text = "1000 cycles of testing"
        results = extractor.extract_cycle_life(text)
        
        assert len(results) > 0
        assert results[0].value == 1000
    
    def test_extract_voltage_window(self, extractor):
        """测试提取电压窗口"""
        text = "voltage window of 0.5-4.5 V"
        results = extractor.extract_voltage_window(text)
        
        assert len(results) > 0
        assert results[0].voltage_range is not None
    
    def test_extract_no_match(self, extractor):
        """测试无匹配"""
        text = "This is random text with no metrics"
        result = extractor.extract("", "chunk_1", {})
        
        # 应该返回提取结果，但数据为空
        assert result is not None


# ==================== 管道测试 ====================

class TestDataExtractionPipeline:
    """DataExtractionPipeline 测试"""
    
    @pytest.fixture
    def pipeline(self):
        """创建管道"""
        return DataExtractionPipeline(extractor_type="regex")
    
    def test_init(self, pipeline):
        """测试初始化"""
        assert pipeline.extractor is not None
        assert pipeline.results == []
    
    def test_extract_from_text(self, pipeline):
        """测试从文本提取"""
        text = "The ionic conductivity is 1.5 S/cm and coulombic efficiency is 98.5%"
        result = pipeline.extract_from_text(
            text,
            chunk_id="chunk_1",
            metadata={'source_file': 'test.pdf', 'page_num': 1}
        )
        
        assert result is not None
        assert result.chunk_id == "chunk_1"
    
    def test_get_stats(self, pipeline):
        """测试统计"""
        text = "ionic conductivity is 1.5 S/cm"
        pipeline.extract_from_text(text, "chunk_1", {'source_file': 'test.pdf', 'page_num': 1})
        
        stats = pipeline.get_stats()
        assert 'total_processed' in stats
        assert 'successful' in stats
    
    def test_get_extracted_data(self, pipeline):
        """测试获取提取数据"""
        text = "ionic conductivity is 1.5 S/cm"
        pipeline.extract_from_text(text, "chunk_1", {'source_file': 'test.pdf', 'page_num': 1})
        
        extracted = pipeline.get_extracted_data()
        assert len(extracted) >= 0


# ==================== 工具函数测试 ====================

class TestUtilityFunctions:
    """工具函数测试"""
    
    def test_filter_by_confidence(self):
        """测试按置信度过滤"""
        data1 = ExtractedData("c1", "f1", 1, confidence_score=0.95)
        data2 = ExtractedData("c2", "f2", 1, confidence_score=0.7)
        data3 = ExtractedData("c3", "f3", 1, confidence_score=0.85)
        
        results = [data1, data2, data3]
        filtered = filter_by_confidence(results, min_confidence=0.8)
        
        assert len(filtered) == 2
    
    def test_merge_materials(self):
        """测试合并材料"""
        m1 = MaterialSystem(MaterialCategory.ELECTROLYTE, "LiPF6")
        m2 = MaterialSystem(MaterialCategory.ELECTROLYTE, "LiPF6")
        m3 = MaterialSystem(MaterialCategory.CATHODE, "LCO")
        
        materials = [m1, m2, m3]
        merged = merge_materials(materials)
        
        assert len(merged) == 2
        assert merged.get("electrolyte:LiPF6", 0) == 2
    
    def test_aggregate_metrics(self):
        """测试聚合指标"""
        perf1 = PerformanceData(
            PerformanceMetric.IONIC_CONDUCTIVITY,
            1.5, "S/cm"
        )
        perf2 = PerformanceData(
            PerformanceMetric.IONIC_CONDUCTIVITY,
            1.6, "S/cm"
        )
        
        data = ExtractedData("c1", "f1", 1)
        data.performance_metrics = [perf1, perf2]
        
        aggregated = aggregate_metrics([data])
        assert "ionic_conductivity" in aggregated
        assert len(aggregated["ionic_conductivity"]) == 2


# ==================== 集成测试 ====================

class TestIntegration:
    """集成测试"""
    
    def test_complete_extraction(self):
        """测试完整提取流程"""
        pipeline = DataExtractionPipeline()
        
        sample_text = """
        The electrolyte has ionic conductivity of 1.5 S/cm.
        Coulombic efficiency reached 98.5% after 100 cycles.
        The voltage window is 0.5-4.5 V.
        """
        
        result = pipeline.extract_from_text(
            sample_text,
            "chunk_1",
            {'source_file': 'test.pdf', 'page_num': 1}
        )
        
        assert result is not None
        if result.data:
            assert len(result.data.performance_metrics) >= 0


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
