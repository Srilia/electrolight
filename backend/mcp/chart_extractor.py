"""
折线图数据提取工具 (Chart Extractor)
主要用于从电池测试曲线图中自动提取X/Y坐标数据
"""

import cv2
import numpy as np
from typing import Dict, List, Tuple, Optional
import logging
from dataclasses import dataclass, asdict
from pathlib import Path

from .utils.image_utils import (
    ImagePreprocessor, EdgeDetector, LineDetector,
    ContourDetector, StructureAnalyzer
)
from .utils.ocr_utils import (
    OCRProcessor, NumberParser, LabelExtractor, TickExtractor
)

logger = logging.getLogger(__name__)


@dataclass
class ChartExtractionResult:
    """图表提取结果"""
    success: bool
    x_values: List[float] = None
    y_values: List[float] = None
    x_unit: str = ""
    y_unit: str = ""
    x_label: str = ""
    y_label: str = ""
    confidence: float = 0.0
    chart_metadata: Dict = None
    error_message: str = ""
    raw_data: Dict = None  # 调试用
    
    def to_dict(self):
        """转换为字典"""
        result = asdict(self)
        # 将None转换为[]或{}
        if result['x_values'] is None:
            result['x_values'] = []
        if result['y_values'] is None:
            result['y_values'] = []
        if result['chart_metadata'] is None:
            result['chart_metadata'] = {}
        if result['raw_data'] is None:
            result['raw_data'] = {}
        return result


class CurveExtractor:
    """曲线提取类"""
    
    @staticmethod
    def find_data_points(
        binary_image: np.ndarray,
        axis_bounds: Tuple[int, int, int, int],
        color_range: Optional[Tuple] = None
    ) -> List[Tuple[int, int]]:
        """
        从二值化图像中找到曲线上的点
        
        Args:
            binary_image: 二值化图像
            axis_bounds: 轴区域 (x_min, y_min, x_max, y_max)
            color_range: 如果是彩色图，可以指定颜色范围来分离不同曲线
            
        Returns:
            [(x, y), ...] 像素坐标
        """
        x_min, y_min, x_max, y_max = axis_bounds
        
        # 提取轴区域内的数据
        data_region = binary_image[y_min:y_max, x_min:x_max]
        
        # 找轮廓
        contours = ContourDetector.find_contours(data_region)
        
        # 过滤轮廓（去掉太小或太大的）
        min_area = (x_max - x_min) * (y_max - y_min) * 0.0005  # 0.05% 最小
        max_area = (x_max - x_min) * (y_max - y_min) * 0.3    # 30% 最大
        contours = ContourDetector.filter_contours_by_area(contours, min_area, max_area)
        
        # 从轮廓中提取点
        points = []
        for contour in contours:
            # 获取轮廓上的点
            epsilon = 0.02 * cv2.arcLength(contour, True)
            approx = cv2.approxPolyDP(contour, epsilon, True)
            
            for point in approx:
                x, y = point[0]
                # 转换回原始坐标系
                points.append((x + x_min, y + y_min))
        
        return points
    
    @staticmethod
    def connect_points(
        points: List[Tuple[int, int]],
        max_distance: float = 50
    ) -> List[List[Tuple[int, int]]]:
        """
        将散点连接成连续的曲线
        
        Args:
            points: 数据点列表
            max_distance: 最大连接距离（像素）
            
        Returns:
            多条曲线 [curve1, curve2, ...]
        """
        if not points:
            return []
        
        points = sorted(points)  # 按x坐标排序
        curves = []
        current_curve = [points[0]]
        
        for point in points[1:]:
            # 计算到当前曲线最后一个点的距离
            last_point = current_curve[-1]
            distance = np.sqrt((point[0] - last_point[0])**2 + 
                              (point[1] - last_point[1])**2)
            
            if distance <= max_distance:
                current_curve.append(point)
            else:
                # 开始新曲线
                if len(current_curve) >= 3:  # 至少3个点
                    curves.append(current_curve)
                current_curve = [point]
        
        # 添加最后的曲线
        if len(current_curve) >= 3:
            curves.append(current_curve)
        
        return curves
    
    @staticmethod
    def smooth_curve(
        points: List[Tuple[int, int]],
        window_size: int = 5
    ) -> List[Tuple[int, int]]:
        """
        平滑曲线上的点
        
        Args:
            points: 数据点列表
            window_size: 平滑窗口大小
            
        Returns:
            平滑后的点列表
        """
        if len(points) < window_size:
            return points
        
        smoothed = []
        half_window = window_size // 2
        
        for i in range(len(points)):
            start = max(0, i - half_window)
            end = min(len(points), i + half_window + 1)
            
            window = points[start:end]
            avg_x = int(np.mean([p[0] for p in window]))
            avg_y = int(np.mean([p[1] for p in window]))
            
            smoothed.append((avg_x, avg_y))
        
        return smoothed


class CoordinateTransformer:
    """坐标系转换类"""
    
    @staticmethod
    def pixel_to_data(
        pixel_points: List[Tuple[int, int]],
        axis_bounds: Tuple[int, int, int, int],
        x_range: Tuple[float, float],
        y_range: Tuple[float, float],
        invert_y: bool = True
    ) -> Tuple[List[float], List[float]]:
        """
        将像素坐标转换为数据坐标
        
        Args:
            pixel_points: 像素坐标 [(px, py), ...]
            axis_bounds: 轴区域 (x_min, y_min, x_max, y_max)
            x_range: 数据X范围 (x_min, x_max)
            y_range: 数据Y范围 (y_min, y_max)
            invert_y: 是否反转Y坐标（因为图像坐标Y向下，数据坐标Y向上）
            
        Returns:
            (x_values, y_values)
        """
        x_min_px, y_min_px, x_max_px, y_max_px = axis_bounds
        x_min_data, x_max_data = x_range
        y_min_data, y_max_data = y_range
        
        x_values = []
        y_values = []
        
        for px, py in pixel_points:
            # 正规化到 [0, 1]
            norm_x = (px - x_min_px) / (x_max_px - x_min_px) if x_max_px != x_min_px else 0
            norm_y = (py - y_min_px) / (y_max_px - y_min_px) if y_max_px != y_min_px else 0
            
            # 限制在 [0, 1]
            norm_x = max(0, min(1, norm_x))
            norm_y = max(0, min(1, norm_y))
            
            # 映射到数据范围
            if invert_y:
                norm_y = 1 - norm_y  # 反转Y
            
            data_x = x_min_data + norm_x * (x_max_data - x_min_data)
            data_y = y_min_data + norm_y * (y_max_data - y_min_data)
            
            x_values.append(data_x)
            y_values.append(data_y)
        
        return x_values, y_values
    
    @staticmethod
    def estimate_data_range(
        tick_data: List[Tuple[float, float, float]],
        axis_bounds: Tuple[int, int, int, int],
        axis_type: str
    ) -> Tuple[float, float]:
        """
        根据刻度估计数据范围
        
        Args:
            tick_data: [(value, position, confidence), ...]
            axis_bounds: 轴区域
            axis_type: 'x' 或 'y'
            
        Returns:
            (min_value, max_value)
        """
        if not tick_data:
            return (0, 100)  # 默认值
        
        values = [v for v, _, _ in tick_data]
        return (min(values), max(values))


class ChartExtractor:
    """图表提取器 - 主类"""
    
    def __init__(self, debug: bool = False):
        """
        初始化图表提取器
        
        Args:
            debug: 是否启用调试模式
        """
        self.debug = debug
    
    def extract(
        self,
        image_path: str,
        chart_type: str = "cycling_curve",
        x_label: Optional[str] = None,
        y_label: Optional[str] = None
    ) -> ChartExtractionResult:
        """
        从图表图像中提取数据
        
        Args:
            image_path: 图像文件路径
            chart_type: 图表类型 ('cycling_curve', 'rate_capability', 'impedance_spectrum')
            x_label: X轴标签（可选，用于override自动检测）
            y_label: Y轴标签（可选，用于override自动检测）
            
        Returns:
            ChartExtractionResult
        """
        try:
            # 1. 加载图像
            image = ImagePreprocessor.load_image(image_path)
            if image is None:
                return ChartExtractionResult(
                    success=False,
                    error_message=f"Failed to load image: {image_path}"
                )
            
            original_image = image.copy()
            
            # 2. 预处理
            preprocessed = ImagePreprocessor.preprocess(
                image,
                denoise=True,
                enhance_contrast=True,
                binary=False
            )
            
            # 3. 检测轴线
            axes_info = LineDetector.detect_axes(preprocessed)
            horizontal_lines = axes_info['horizontal_lines']
            vertical_lines = axes_info['vertical_lines']
            
            if not horizontal_lines or not vertical_lines:
                return ChartExtractionResult(
                    success=False,
                    error_message="Failed to detect chart axes"
                )
            
            # 4. 确定轴区域
            axis_bounds = StructureAnalyzer.find_axis_bounds(
                preprocessed, horizontal_lines, vertical_lines
            )
            if axis_bounds is None:
                return ChartExtractionResult(
                    success=False,
                    error_message="Failed to determine axis bounds"
                )
            
            # 5. 提取轴标签
            detected_x_label = LabelExtractor.extract_axis_labels(
                original_image, axis_bounds, 'bottom'
            ) or x_label or "X"
            detected_y_label = LabelExtractor.extract_axis_labels(
                original_image, axis_bounds, 'left'
            ) or y_label or "Y"
            
            # 6. 解析轴标签
            x_label_info = LabelExtractor.parse_axis_label(detected_x_label)
            y_label_info = LabelExtractor.parse_axis_label(detected_y_label)
            
            # 7. 提取刻度
            x_ticks = TickExtractor.extract_ticks(original_image, axis_bounds, 'x')
            y_ticks = TickExtractor.extract_ticks(original_image, axis_bounds, 'y')
            
            # 8. 估计数据范围
            x_range = CoordinateTransformer.estimate_data_range(x_ticks, axis_bounds, 'x')
            y_range = CoordinateTransformer.estimate_data_range(y_ticks, axis_bounds, 'y')
            
            # 9. 二值化以提取曲线
            binary = ImagePreprocessor.binary_threshold(preprocessed, method='otsu')
            
            # 10. 找到数据点
            pixel_points = CurveExtractor.find_data_points(binary, axis_bounds)
            
            if not pixel_points:
                return ChartExtractionResult(
                    success=False,
                    error_message="No data points detected in chart"
                )
            
            # 11. 连接点形成曲线
            curves = CurveExtractor.connect_points(pixel_points)
            
            if not curves:
                return ChartExtractionResult(
                    success=False,
                    error_message="Failed to form curves from data points"
                )
            
            # 12. 使用第一条曲线（最长的）
            main_curve = max(curves, key=len)
            main_curve = CurveExtractor.smooth_curve(main_curve)
            
            # 13. 转换坐标
            x_values, y_values = CoordinateTransformer.pixel_to_data(
                main_curve, axis_bounds, x_range, y_range
            )
            
            # 14. 计算置信度
            confidence = self._calculate_confidence(
                len(pixel_points), len(curves), len(x_ticks), len(y_ticks)
            )
            
            # 成功！
            return ChartExtractionResult(
                success=True,
                x_values=x_values,
                y_values=y_values,
                x_unit=x_label_info['unit'],
                y_unit=y_label_info['unit'],
                x_label=x_label_info['name'],
                y_label=y_label_info['name'],
                confidence=confidence,
                chart_metadata={
                    'num_curves': len(curves),
                    'data_points': len(main_curve),
                    'axes_detected': True,
                    'image_size': image.shape,
                    'axis_bounds': axis_bounds,
                    'x_range': x_range,
                    'y_range': y_range
                }
            )
        
        except Exception as e:
            logger.exception(f"Error extracting chart: {e}")
            return ChartExtractionResult(
                success=False,
                error_message=f"Extraction error: {str(e)}"
            )
    
    def _calculate_confidence(
        self,
        num_pixels: int,
        num_curves: int,
        num_x_ticks: int,
        num_y_ticks: int
    ) -> float:
        """计算提取的置信度"""
        # 简单的启发式方法
        confidence = 0.5
        
        # 有足够的像素点 (+0.2)
        if num_pixels > 50:
            confidence += 0.2
        
        # 只有一条曲线 (+0.15)
        if num_curves == 1:
            confidence += 0.15
        
        # 检测到刻度 (+0.15)
        if num_x_ticks > 2 and num_y_ticks > 2:
            confidence += 0.15
        
        return min(1.0, confidence)
