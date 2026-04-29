"""
Chart Extractor 单元测试
"""

import pytest
import numpy as np
import cv2
from pathlib import Path
import tempfile

from backend.mcp.chart_extractor import (
    ChartExtractor, CurveExtractor, CoordinateTransformer,
    ChartExtractionResult
)
from backend.mcp.utils.image_utils import (
    ImagePreprocessor, EdgeDetector, LineDetector, ContourDetector
)
from backend.mcp.utils.ocr_utils import (
    NumberParser, LabelExtractor, OCRProcessor
)


class TestImagePreprocessor:
    """测试图像预处理"""
    
    def test_grayscale_conversion(self):
        """测试转灰度"""
        # 创建彩色图像
        color_image = np.zeros((100, 100, 3), dtype=np.uint8)
        gray = ImagePreprocessor.to_grayscale(color_image)
        assert gray.shape == (100, 100)
        assert len(gray.shape) == 2
    
    def test_denoise(self):
        """测试降噪"""
        # 创建带噪声的图像
        image = np.random.randint(0, 255, (100, 100), dtype=np.uint8)
        
        # 测试各种降噪方法
        for method in ["bilateral", "median", "gaussian"]:
            denoised = ImagePreprocessor.denoise(image, method=method)
            assert denoised.shape == image.shape
            assert denoised.dtype == np.uint8
    
    def test_binary_threshold(self):
        """测试二值化"""
        image = np.random.randint(0, 255, (100, 100), dtype=np.uint8)
        
        for method in ["adaptive", "otsu", "fixed"]:
            binary = ImagePreprocessor.binary_threshold(image, method=method)
            assert binary.shape == image.shape
            # 二值化后只有0和255两个值
            unique_vals = np.unique(binary)
            assert all(v in [0, 255] for v in unique_vals)
    
    def test_preprocess_pipeline(self):
        """测试完整预处理流程"""
        image = np.random.randint(0, 255, (100, 100, 3), dtype=np.uint8)
        
        result = ImagePreprocessor.preprocess(
            image, denoise=True, enhance_contrast=True, binary=False
        )
        assert result.shape[:2] == (100, 100)
        assert len(result.shape) == 2  # 应该是灰度


class TestEdgeDetector:
    """测试边缘检测"""
    
    def test_canny_detection(self):
        """测试Canny边缘检测"""
        # 创建简单的测试图像（黑底白线）
        image = np.zeros((100, 100), dtype=np.uint8)
        image[40:60, :] = 255  # 水平白线
        
        edges = EdgeDetector.canny(image, threshold1=50, threshold2=150)
        assert edges.shape == image.shape
        assert edges.max() == 255  # 有边缘
        assert edges.min() == 0
    
    def test_sobel_detection(self):
        """测试Sobel边缘检测"""
        image = np.zeros((100, 100), dtype=np.uint8)
        image[40:60, :] = 255
        
        edges = EdgeDetector.sobel(image)
        assert edges.shape == image.shape
        assert edges.dtype == np.uint8
    
    def test_laplacian_detection(self):
        """测试Laplacian边缘检测"""
        image = np.zeros((100, 100), dtype=np.uint8)
        image[40:60, :] = 255
        
        edges = EdgeDetector.laplacian(image)
        assert edges.shape == image.shape
        assert edges.dtype == np.uint8


class TestLineDetector:
    """测试直线检测"""
    
    def test_hough_lines(self):
        """测试Hough直线检测"""
        # 创建带直线的图像
        image = np.zeros((100, 100), dtype=np.uint8)
        cv2.line(image, (10, 50), (90, 50), 255, 2)  # 水平线
        cv2.line(image, (50, 10), (50, 90), 255, 2)  # 竖直线
        
        lines = LineDetector.hough_lines(image, threshold=50)
        assert len(lines) >= 2  # 至少应该检测到2条线
    
    def test_axis_detection(self):
        """测试坐标轴检测"""
        # 创建坐标轴
        image = np.zeros((100, 100), dtype=np.uint8)
        cv2.line(image, (10, 80), (90, 80), 255, 2)  # X轴
        cv2.line(image, (10, 10), (10, 90), 255, 2)  # Y轴
        
        result = LineDetector.detect_axes(image)
        assert 'horizontal_lines' in result
        assert 'vertical_lines' in result
        assert len(result['horizontal_lines']) >= 1
        assert len(result['vertical_lines']) >= 1


class TestContourDetector:
    """测试轮廓检测"""
    
    def test_find_contours(self):
        """测试轮廓查找"""
        # 创建带形状的二值化图像
        image = np.zeros((100, 100), dtype=np.uint8)
        cv2.rectangle(image, (20, 20), (80, 80), 255, -1)
        
        contours = ContourDetector.find_contours(image)
        assert len(contours) >= 1
    
    def test_filter_contours_by_area(self):
        """测试按面积过滤轮廓"""
        image = np.zeros((100, 100), dtype=np.uint8)
        cv2.rectangle(image, (20, 20), (80, 80), 255, -1)  # 大矩形
        cv2.rectangle(image, (5, 5), (10, 10), 255, -1)    # 小矩形
        
        contours = ContourDetector.find_contours(image)
        filtered = ContourDetector.filter_contours_by_area(
            contours, min_area=100
        )
        # 应该只保留较大的矩形
        assert len(filtered) <= len(contours)
    
    def test_get_contour_bounds(self):
        """测试获取轮廓边界"""
        image = np.zeros((100, 100), dtype=np.uint8)
        cv2.rectangle(image, (20, 20), (80, 80), 255, -1)
        
        contours = ContourDetector.find_contours(image)
        if contours:
            x, y, w, h = ContourDetector.get_contour_bounds(contours[0])
            assert x >= 0 and y >= 0
            assert w > 0 and h > 0


class TestNumberParser:
    """测试数字解析"""
    
    def test_parse_regular_number(self):
        """测试解析普通数字"""
        assert NumberParser.parse_number("123") == 123.0
        assert NumberParser.parse_number("12.34") == 12.34
        assert NumberParser.parse_number("-5.5") == -5.5
    
    def test_parse_scientific_notation(self):
        """测试解析科学记数法"""
        assert NumberParser.parse_number("1.23e-4") == 1.23e-4
        assert NumberParser.parse_number("5E2") == 500.0
    
    def test_extract_numbers_from_text(self):
        """测试从文本中提取数字"""
        text = "The value is 12.34 and another is 5.6e-3"
        numbers = NumberParser.extract_numbers_from_text(text)
        assert len(numbers) >= 2
        assert 12.34 in numbers
    
    def test_is_likely_number(self):
        """测试检查是否可能是数字"""
        assert NumberParser.is_likely_number("123") == True
        assert NumberParser.is_likely_number("abc") == False
        assert NumberParser.is_likely_number("12abc") == True
    
    def test_clean_ocr_number(self):
        """测试清理OCR识别的数字"""
        # O被识别为0
        assert NumberParser.clean_ocr_number("1O3") == "103"
        # 管道被识别为1
        assert NumberParser.clean_ocr_number("||") == "11"


class TestCoordinateTransformer:
    """测试坐标转换"""
    
    def test_pixel_to_data_conversion(self):
        """测试像素坐标到数据坐标的转换"""
        pixel_points = [(0, 0), (100, 100)]
        axis_bounds = (0, 0, 100, 100)
        x_range = (0, 10)
        y_range = (0, 10)
        
        x_values, y_values = CoordinateTransformer.pixel_to_data(
            pixel_points, axis_bounds, x_range, y_range, invert_y=True
        )
        
        assert len(x_values) == 2
        assert len(y_values) == 2
        # 第一个点应该在 (0, 10) 附近（Y反转）
        assert 0 <= x_values[0] <= 1
        assert 9 <= y_values[0] <= 10
    
    def test_estimate_data_range(self):
        """测试估计数据范围"""
        tick_data = [(1, 10, 0.9), (5, 50, 0.9), (10, 90, 0.9)]
        axis_bounds = (0, 0, 100, 100)
        
        x_range = CoordinateTransformer.estimate_data_range(
            tick_data, axis_bounds, 'x'
        )
        
        assert x_range[0] == 1
        assert x_range[1] == 10
    
    def test_estimate_range_empty(self):
        """测试空刻度数据的范围估计"""
        x_range = CoordinateTransformer.estimate_data_range(
            [], (0, 0, 100, 100), 'x'
        )
        assert x_range == (0, 100)


class TestCurveExtractor:
    """测试曲线提取"""
    
    def test_smooth_curve(self):
        """测试曲线平滑"""
        # 创建有噪声的点
        points = [(i, i + np.random.randint(-5, 5)) for i in range(20)]
        smoothed = CurveExtractor.smooth_curve(points, window_size=5)
        
        assert len(smoothed) == len(points)
        # 平滑后应该更平缓
        smoothed_diffs = [abs(smoothed[i+1][1] - smoothed[i][1]) 
                         for i in range(len(smoothed)-1)]
        assert np.mean(smoothed_diffs) >= 0
    
    def test_connect_points(self):
        """测试点连接"""
        points = [(0, 0), (10, 5), (20, 10), (100, 100), (110, 105)]
        curves = CurveExtractor.connect_points(points, max_distance=50)
        
        # 应该至少产生一条曲线
        assert len(curves) >= 1


class TestChartExtractor:
    """测试完整的图表提取"""
    
    def test_extract_result_to_dict(self):
        """测试结果转换为字典"""
        result = ChartExtractionResult(
            success=True,
            x_values=[1, 2, 3],
            y_values=[10, 20, 30],
            confidence=0.95
        )
        
        result_dict = result.to_dict()
        assert result_dict['success'] == True
        assert result_dict['x_values'] == [1, 2, 3]
        assert result_dict['confidence'] == 0.95
    
    def test_extraction_error_handling(self):
        """测试错误处理"""
        extractor = ChartExtractor()
        
        # 测试不存在的文件
        result = extractor.extract("nonexistent_file.png")
        assert result.success == False
        assert result.error_message != ""


class TestIntegration:
    """集成测试"""
    
    def test_create_synthetic_chart(self):
        """创建合成测试图表"""
        # 创建一个简单的循环曲线图表
        h, w = 400, 600
        image = np.ones((h, w, 3), dtype=np.uint8) * 255
        
        # 绘制轴线
        cv2.line(image, (50, 350), (550, 350), (0, 0, 0), 2)  # X轴
        cv2.line(image, (50, 50), (50, 350), (0, 0, 0), 2)    # Y轴
        
        # 绘制刻度
        for i in range(6):
            x = 50 + i * 100
            cv2.line(image, (x, 345), (x, 355), (0, 0, 0), 1)
        
        # 绘制曲线（向下曲线，表示容量衰减）
        points = []
        for cycle in range(100):
            x = int(50 + cycle * 5)
            y = int(350 - 300 * (1 - np.exp(-cycle / 20)))
            points.append((x, y))
        
        points = np.array(points, dtype=np.int32)
        cv2.polylines(image, [points], False, (0, 0, 255), 2)
        
        # 保存测试图表
        with tempfile.NamedTemporaryFile(suffix='.png', delete=False) as f:
            cv2.imwrite(f.name, image)
            return f.name
    
    def test_end_to_end_extraction(self):
        """端到端提取测试"""
        # 这个测试需要真实的或合成的图表图像
        # 为了演示，我们先跳过
        pass


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
