"""
图像处理工具 - 用于图表提取的基础图像处理操作
"""

import cv2
import numpy as np
from typing import Tuple, Optional, List
import logging

logger = logging.getLogger(__name__)


class ImagePreprocessor:
    """图像预处理类"""
    
    @staticmethod
    def load_image(image_path: str) -> Optional[np.ndarray]:
        """
        加载图像
        
        Args:
            image_path: 图像文件路径
            
        Returns:
            numpy array 或 None (如果加载失败)
        """
        try:
            image = cv2.imread(image_path)
            if image is None:
                logger.error(f"Failed to load image: {image_path}")
                return None
            return image
        except Exception as e:
            logger.error(f"Error loading image: {e}")
            return None
    
    @staticmethod
    def to_grayscale(image: np.ndarray) -> np.ndarray:
        """转换为灰度图"""
        if len(image.shape) == 3:
            return cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        return image
    
    @staticmethod
    def denoise(image: np.ndarray, method: str = "bilateral") -> np.ndarray:
        """
        图像降噪
        
        Args:
            image: 输入图像
            method: 降噪方法 ("bilateral", "median", "gaussian")
            
        Returns:
            降噪后的图像
        """
        if method == "bilateral":
            return cv2.bilateralFilter(image, 9, 75, 75)
        elif method == "median":
            return cv2.medianBlur(image, 5)
        elif method == "gaussian":
            return cv2.GaussianBlur(image, (5, 5), 0)
        else:
            return image
    
    @staticmethod
    def enhance_contrast(image: np.ndarray) -> np.ndarray:
        """使用CLAHE增强对比度"""
        if len(image.shape) == 3:
            image = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        
        clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
        return clahe.apply(image)
    
    @staticmethod
    def binary_threshold(image: np.ndarray, method: str = "adaptive") -> np.ndarray:
        """
        二值化处理
        
        Args:
            image: 灰度图像
            method: 二值化方法 ("adaptive", "otsu", "fixed")
            
        Returns:
            二值化后的图像
        """
        if method == "adaptive":
            return cv2.adaptiveThreshold(
                image, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
                cv2.THRESH_BINARY, 11, 2
            )
        elif method == "otsu":
            _, binary = cv2.threshold(image, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
            return binary
        else:
            _, binary = cv2.threshold(image, 127, 255, cv2.THRESH_BINARY)
            return binary
    
    @staticmethod
    def invert(image: np.ndarray) -> np.ndarray:
        """反转图像"""
        return cv2.bitwise_not(image)
    
    @staticmethod
    def preprocess(
        image: np.ndarray,
        denoise: bool = True,
        enhance_contrast: bool = True,
        binary: bool = False
    ) -> np.ndarray:
        """
        完整预处理流程
        
        Args:
            image: 输入图像
            denoise: 是否降噪
            enhance_contrast: 是否增强对比度
            binary: 是否二值化
            
        Returns:
            预处理后的图像
        """
        # 转灰度
        if len(image.shape) == 3:
            image = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        
        # 降噪
        if denoise:
            image = ImagePreprocessor.denoise(image)
        
        # 增强对比度
        if enhance_contrast:
            image = ImagePreprocessor.enhance_contrast(image)
        
        # 二值化
        if binary:
            image = ImagePreprocessor.binary_threshold(image)
        
        return image


class EdgeDetector:
    """边缘检测工具"""
    
    @staticmethod
    def canny(image: np.ndarray, threshold1: int = 50, threshold2: int = 150) -> np.ndarray:
        """Canny边缘检测"""
        return cv2.Canny(image, threshold1, threshold2)
    
    @staticmethod
    def sobel(image: np.ndarray) -> np.ndarray:
        """Sobel边缘检测"""
        sobelx = cv2.Sobel(image, cv2.CV_64F, 1, 0, ksize=5)
        sobely = cv2.Sobel(image, cv2.CV_64F, 0, 1, ksize=5)
        return np.sqrt(sobelx**2 + sobely**2).astype(np.uint8)
    
    @staticmethod
    def laplacian(image: np.ndarray) -> np.ndarray:
        """Laplacian边缘检测"""
        return cv2.Laplacian(image, cv2.CV_64F).astype(np.uint8)


class LineDetector:
    """直线检测工具"""
    
    @staticmethod
    def hough_lines(
        image: np.ndarray,
        rho: float = 1,
        theta: float = np.pi/180,
        threshold: int = 50,
        min_line_length: int = 50,
        max_line_gap: int = 10
    ) -> List[Tuple[int, int, int, int]]:
        """
        Hough变换检测直线
        
        Returns:
            直线列表 [(x1, y1, x2, y2), ...]
        """
        lines = cv2.HoughLinesP(
            image,
            rho=rho,
            theta=theta,
            threshold=threshold,
            minLineLength=min_line_length,
            maxLineGap=max_line_gap
        )
        
        if lines is None:
            return []
        
        return [tuple(line[0]) for line in lines]
    
    @staticmethod
    def detect_axes(
        image: np.ndarray,
        edge_threshold: Tuple[int, int] = (50, 150)
    ) -> dict:
        """
        检测图表的坐标轴
        
        Returns:
            {'horizontal_lines': [...], 'vertical_lines': [...]}
        """
        # 边缘检测
        edges = EdgeDetector.canny(image, edge_threshold[0], edge_threshold[1])
        
        # 检测直线
        lines = LineDetector.hough_lines(edges)
        
        # 分离水平和竖直线
        horizontal_lines = []
        vertical_lines = []
        
        for x1, y1, x2, y2 in lines:
            angle = np.abs(np.arctan2(y2 - y1, x2 - x1) * 180 / np.pi)
            
            # 水平线 (角度接近 0 或 180度)
            if angle < 10 or angle > 170:
                horizontal_lines.append((x1, y1, x2, y2))
            # 竖直线 (角度接近 90度)
            elif 80 < angle < 100:
                vertical_lines.append((x1, y1, x2, y2))
        
        return {
            'horizontal_lines': horizontal_lines,
            'vertical_lines': vertical_lines,
            'all_lines': lines
        }


class ContourDetector:
    """轮廓检测工具"""
    
    @staticmethod
    def find_contours(image: np.ndarray) -> List[np.ndarray]:
        """查找轮廓"""
        contours, _ = cv2.findContours(image, cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)
        return contours
    
    @staticmethod
    def filter_contours_by_area(
        contours: List[np.ndarray],
        min_area: int = 100,
        max_area: Optional[int] = None
    ) -> List[np.ndarray]:
        """按面积过滤轮廓"""
        filtered = []
        for contour in contours:
            area = cv2.contourArea(contour)
            if min_area <= area <= (max_area or float('inf')):
                filtered.append(contour)
        return filtered
    
    @staticmethod
    def get_contour_bounds(contour: np.ndarray) -> Tuple[int, int, int, int]:
        """获取轮廓的边界框 (x, y, w, h)"""
        return cv2.boundingRect(contour)
    
    @staticmethod
    def filter_contours_by_position(
        contours: List[np.ndarray],
        image_shape: Tuple[int, int],
        margin_ratio: float = 0.05
    ) -> List[np.ndarray]:
        """
        过滤掉图像边缘的轮廓（可能是边界）
        """
        h, w = image_shape
        margin_x = int(w * margin_ratio)
        margin_y = int(h * margin_ratio)
        
        filtered = []
        for contour in contours:
            x, y, width, height = cv2.boundingRect(contour)
            if (margin_x < x < w - margin_x and
                margin_y < y < h - margin_y):
                filtered.append(contour)
        
        return filtered


class StructureAnalyzer:
    """图表结构分析"""
    
    @staticmethod
    def find_axis_bounds(
        image: np.ndarray,
        horizontal_lines: List[Tuple[int, int, int, int]],
        vertical_lines: List[Tuple[int, int, int, int]]
    ) -> Optional[Tuple[int, int, int, int]]:
        """
        根据检测到的轴线找到图表区域
        
        Returns:
            (x_min, y_min, x_max, y_max) 或 None
        """
        if not horizontal_lines or not vertical_lines:
            return None
        
        h, w = image.shape[:2]
        
        # 找最长的线作为主轴
        longest_h = max(horizontal_lines, key=lambda l: abs(l[2] - l[0]))
        longest_v = max(vertical_lines, key=lambda l: abs(l[3] - l[1]))
        
        x_min = min(longest_v[0], longest_v[2])
        x_max = max(longest_v[0], longest_v[2])
        y_min = min(longest_h[1], longest_h[3])
        y_max = max(longest_h[1], longest_h[3])
        
        return (x_min, y_min, x_max, y_max)
