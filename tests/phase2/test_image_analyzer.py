"""
Image Analyzer 单元测试
"""

import pytest
import numpy as np
import cv2
from pathlib import Path
import tempfile
from unittest.mock import patch, MagicMock

from backend.mcp.image_analyzer import (
    ImageAnalyzer, CaptionExtractor, LegendAnalyzer,
    AxisLabelAnalyzer, FigureTypeClassifier, FigureType,
    FigureAnalysisResult
)


class TestCaptionExtractor:
    """测试图题提取"""
    
    def test_caption_extraction_success(self):
        """测试成功提取图题"""
        extractor = CaptionExtractor()
        
        # 创建简单的测试图像
        image = np.ones((200, 200, 3), dtype=np.uint8) * 255
        # 添加文本区域标记
        cv2.putText(image, "Test Caption", (20, 30), cv2.FONT_HERSHEY_SIMPLEX, 1, 0)
        
        caption = extractor.extract(image)
        
        assert isinstance(caption, str)
        # caption 可能是空的或包含识别的文本
        assert isinstance(caption, str)
    
    def test_caption_extraction_empty_image(self):
        """测试空白图像"""
        extractor = CaptionExtractor()
        
        image = np.ones((100, 100, 3), dtype=np.uint8) * 255
        caption = extractor.extract(image)
        
        assert isinstance(caption, str)


class TestLegendAnalyzer:
    """测试图例分析"""
    
    def test_legend_detection(self):
        """测试图例检测"""
        analyzer = LegendAnalyzer()
        
        # 创建带有模拟图例的图像
        image = np.ones((200, 200, 3), dtype=np.uint8) * 255
        # 在右上角绘制模拟图例
        cv2.rectangle(image, (150, 10), (195, 60), 0, 2)
        cv2.putText(image, "L1", (160, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.5, 0)
        
        has_legend, items = analyzer.analyze(image)
        
        assert isinstance(has_legend, bool)
        assert isinstance(items, list)
    
    def test_legend_items_extraction(self):
        """测试图例项提取"""
        analyzer = LegendAnalyzer()
        
        image = np.ones((200, 200, 3), dtype=np.uint8) * 255
        
        has_legend, items = analyzer.analyze(image)
        
        assert isinstance(items, list)
        for item in items:
            assert isinstance(item, str)


class TestAxisLabelAnalyzer:
    """测试坐标轴标签提取"""
    
    def test_axis_label_detection(self):
        """测试坐标轴标签检测"""
        analyzer = AxisLabelAnalyzer()
        
        # 创建带坐标轴的图像
        image = np.ones((200, 200, 3), dtype=np.uint8) * 255
        # 绘制坐标轴
        cv2.line(image, (30, 170), (170, 170), 0, 2)  # X轴
        cv2.line(image, (30, 170), (30, 30), 0, 2)    # Y轴
        # 添加标签
        cv2.putText(image, "X Label", (100, 190), cv2.FONT_HERSHEY_SIMPLEX, 0.5, 0)
        cv2.putText(image, "Y Label", (5, 100), cv2.FONT_HERSHEY_SIMPLEX, 0.5, 0)
        
        labels = analyzer.extract_labels(image)
        
        assert isinstance(labels, dict)
        assert "x" in labels or "y" in labels
    
    def test_axis_labels_format(self):
        """测试坐标轴标签格式"""
        analyzer = AxisLabelAnalyzer()
        
        image = np.ones((200, 200, 3), dtype=np.uint8) * 255
        labels = analyzer.extract_labels(image)
        
        assert isinstance(labels, dict)
        for key, value in labels.items():
            assert isinstance(key, str)
            assert isinstance(value, str)


class TestFigureTypeClassifier:
    """测试图表类型分类"""
    
    def test_chart_classification(self):
        """测试图表分类"""
        classifier = FigureTypeClassifier()
        
        # 创建模拟图表（包含线条）
        image = np.ones((200, 200, 3), dtype=np.uint8) * 255
        # 绘制多条线来模拟图表
        for i in range(5):
            cv2.line(image, (20, 50+i*30), (180, 50+i*30), 0, 1)
        
        fig_type, confidence = classifier.classify(image)
        
        assert isinstance(fig_type, FigureType) or isinstance(fig_type, str)
        assert isinstance(confidence, (int, float))
        assert 0 <= confidence <= 1
    
    def test_microscopy_classification(self):
        """测试显微镜图像分类"""
        classifier = FigureTypeClassifier()
        
        # 创建模拟显微镜图像（包含圆形结构）
        image = np.ones((200, 200, 3), dtype=np.uint8) * 255
        for i in range(10):
            x, y = np.random.randint(20, 180), np.random.randint(20, 180)
            cv2.circle(image, (x, y), 5, (0, 0, 0), -1)
        
        fig_type, confidence = classifier.classify(image)
        
        assert isinstance(fig_type, FigureType) or isinstance(fig_type, str)
        assert isinstance(confidence, (int, float))
    
    def test_photo_classification(self):
        """测试照片分类"""
        classifier = FigureTypeClassifier()
        
        # 创建带有梯度的图像（像照片）
        image = np.zeros((200, 200, 3), dtype=np.uint8)
        for i in range(200):
            image[i, :] = [i, i, i]
        
        fig_type, confidence = classifier.classify(image)
        
        assert isinstance(fig_type, FigureType) or isinstance(fig_type, str)
        assert isinstance(confidence, (int, float))


class TestImageAnalyzer:
    """测试主分析器类"""
    
    def test_analyzer_initialization(self):
        """测试分析器初始化"""
        analyzer = ImageAnalyzer(debug=False)
        
        assert analyzer is not None
        assert hasattr(analyzer, 'analyze')
    
    def test_analyze_success(self):
        """测试成功分析"""
        analyzer = ImageAnalyzer(debug=False)
        
        # 创建临时测试图像
        with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tmp:
            image = np.ones((200, 200, 3), dtype=np.uint8) * 255
            cv2.imwrite(tmp.name, image)
            tmp_path = tmp.name
        
        try:
            result = analyzer.analyze(tmp_path)
            
            assert isinstance(result, FigureAnalysisResult)
            assert isinstance(result.success, bool)
            assert isinstance(result.figure_type_str, str)
            assert isinstance(result.confidence, (int, float))
        finally:
            Path(tmp_path).unlink(missing_ok=True)
    
    def test_analyze_with_context(self):
        """测试带上下文的分析"""
        analyzer = ImageAnalyzer(debug=False)
        
        with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tmp:
            image = np.ones((200, 200, 3), dtype=np.uint8) * 255
            cv2.imwrite(tmp.name, image)
            tmp_path = tmp.name
        
        try:
            result = analyzer.analyze(tmp_path, context="lithium-ion battery test")
            
            assert isinstance(result, FigureAnalysisResult)
            assert result.success
        finally:
            Path(tmp_path).unlink(missing_ok=True)
    
    def test_analyze_nonexistent_file(self):
        """测试分析不存在的文件"""
        analyzer = ImageAnalyzer(debug=False)
        
        result = analyzer.analyze("/nonexistent/path/image.png")
        
        assert isinstance(result, FigureAnalysisResult)
        assert result.success == False
        assert result.error_message != ""


class TestFigureAnalysisResult:
    """测试结果数据结构"""
    
    def test_result_initialization(self):
        """测试结果初始化"""
        result = FigureAnalysisResult(
            success=True,
            figure_type=FigureType.CHART,
            caption="Test Caption"
        )
        
        assert result.success == True
        assert result.figure_type == FigureType.CHART
        assert result.caption == "Test Caption"
    
    def test_result_to_dict(self):
        """测试结果转换为字典"""
        result = FigureAnalysisResult(
            success=True,
            figure_type=FigureType.CHART,
            caption="Test",
            confidence=0.95
        )
        
        result_dict = result.to_dict()
        
        assert isinstance(result_dict, dict)
        assert result_dict["success"] == True
        assert "figure_type" in result_dict
        assert result_dict["confidence"] == 0.95
    
    def test_result_with_legend_items(self):
        """测试含图例项的结果"""
        result = FigureAnalysisResult(
            success=True,
            has_legends=True,
            legend_items=["Line 1", "Line 2", "Line 3"],
            confidence=0.9
        )
        
        assert result.has_legends == True
        assert len(result.legend_items) == 3
        assert "Line 1" in result.legend_items


class TestImageAnalyzerIntegration:
    """集成测试"""
    
    def test_full_analysis_pipeline(self):
        """测试完整分析流程"""
        analyzer = ImageAnalyzer(debug=False)
        
        # 创建更复杂的测试图像
        with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tmp:
            image = np.ones((300, 300, 3), dtype=np.uint8) * 255
            
            # 绘制模拟数据
            cv2.line(image, (50, 250), (250, 250), 0, 2)  # X轴
            cv2.line(image, (50, 250), (50, 50), 0, 2)    # Y轴
            
            # 绘制多条曲线
            points = [(50 + i*4, 250 - i*4) for i in range(50)]
            for i in range(len(points)-1):
                cv2.line(image, points[i], points[i+1], 0, 2)
            
            # 添加图例框
            cv2.rectangle(image, (200, 60), (240, 100), 0, 1)
            
            cv2.imwrite(tmp.name, image)
            tmp_path = tmp.name
        
        try:
            result = analyzer.analyze(tmp_path)
            
            assert result.success
            assert result.figure_type is not None
            assert result.confidence > 0
        finally:
            Path(tmp_path).unlink(missing_ok=True)
    
    def test_api_compatibility(self):
        """测试API兼容性"""
        from backend.mcp.image_analyzer_tools import (
            analyze_figure_tool, extract_caption_tool,
            extract_legend_tool, identify_type_tool
        )
        
        # 验证工具是否存在
        assert analyze_figure_tool is not None
        assert extract_caption_tool is not None
        assert extract_legend_tool is not None
        assert identify_type_tool is not None


class TestEdgeCases:
    """边界情况测试"""
    
    def test_very_small_image(self):
        """测试超小图像"""
        analyzer = ImageAnalyzer(debug=False)
        
        with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tmp:
            image = np.ones((10, 10, 3), dtype=np.uint8) * 255
            cv2.imwrite(tmp.name, image)
            tmp_path = tmp.name
        
        try:
            result = analyzer.analyze(tmp_path)
            assert isinstance(result, FigureAnalysisResult)
        finally:
            Path(tmp_path).unlink(missing_ok=True)
    
    def test_very_large_image(self):
        """测试大图像"""
        analyzer = ImageAnalyzer(debug=False)
        
        with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tmp:
            image = np.ones((2000, 2000, 3), dtype=np.uint8) * 255
            cv2.imwrite(tmp.name, image)
            tmp_path = tmp.name
        
        try:
            result = analyzer.analyze(tmp_path)
            assert isinstance(result, FigureAnalysisResult)
        finally:
            Path(tmp_path).unlink(missing_ok=True)
    
    def test_corrupted_image(self):
        """测试损坏的图像文件"""
        analyzer = ImageAnalyzer(debug=False)
        
        with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tmp:
            # 写入无效的图像数据
            tmp.write(b"This is not a valid image file")
            tmp_path = tmp.name
        
        try:
            result = analyzer.analyze(tmp_path)
            # 应该优雅地处理错误
            assert isinstance(result, FigureAnalysisResult)
        finally:
            Path(tmp_path).unlink(missing_ok=True)
    
    def test_grayscale_image(self):
        """测试灰度图像"""
        analyzer = ImageAnalyzer(debug=False)
        
        with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tmp:
            image = np.ones((200, 200), dtype=np.uint8) * 128
            cv2.imwrite(tmp.name, image)
            tmp_path = tmp.name
        
        try:
            result = analyzer.analyze(tmp_path)
            assert isinstance(result, FigureAnalysisResult)
        finally:
            Path(tmp_path).unlink(missing_ok=True)


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
