"""
图片内容分析工具 (Image Analyzer)
从论文中的图表和图像提取元信息：图题、图例、关键发现等
"""

import cv2
import numpy as np
from typing import Dict, List, Tuple, Optional, Any
import logging
from dataclasses import dataclass, asdict
from enum import Enum

from backend.mcp.utils.ocr_utils import OCRProcessor, LabelExtractor

logger = logging.getLogger(__name__)


class FigureType(Enum):
    """图表类型枚举"""
    CHART = "chart"                    # 折线图、柱状图等
    MICROSCOPY = "microscopy"          # 显微镜图像
    SPECTRUM = "spectrum"              # 光谱图
    STRUCTURE = "structure"            # 结构图
    TABLE = "table"                    # 表格
    PHOTOGRAPH = "photograph"          # 照片
    DIAGRAM = "diagram"                # 示意图
    OTHER = "other"                    # 其他


@dataclass
class FigureAnalysisResult:
    """图片分析结果"""
    success: bool
    figure_type: Optional[FigureType] = None
    figure_type_str: str = ""
    caption: str = ""                  # 图题
    title: str = ""                    # 标题
    key_findings: List[str] = None     # 关键发现列表
    has_legends: bool = False          # 是否有图例
    legend_items: List[str] = None     # 图例项列表
    has_table: bool = False            # 是否包含表格数据
    axis_labels: Dict[str, str] = None # 坐标轴标签
    structured_data: Dict[str, Any] = None  # 结构化数据
    confidence: float = 0.0            # 置信度
    ocr_text: str = ""                 # 提取的所有文本
    error_message: str = ""            # 错误信息
    metadata: Dict[str, Any] = None    # 其他元数据
    
    def __post_init__(self):
        if self.key_findings is None:
            self.key_findings = []
        if self.legend_items is None:
            self.legend_items = []
        if self.axis_labels is None:
            self.axis_labels = {}
        if self.structured_data is None:
            self.structured_data = {}
        if self.metadata is None:
            self.metadata = {}
        if self.figure_type and not self.figure_type_str:
            self.figure_type_str = self.figure_type.value
    
    def to_dict(self):
        """转换为字典"""
        result = asdict(self)
        if self.figure_type:
            result['figure_type'] = self.figure_type.value
        return result


class CaptionExtractor:
    """图题提取器"""
    
    @staticmethod
    def extract_caption_region(image: np.ndarray) -> Optional[Tuple[int, int, int, int]]:
        """
        从图像中识别可能的图题区域
        图题通常在图表下方或上方
        
        Returns:
            (x, y, width, height) 或 None
        """
        h, w = image.shape[:2]
        
        # 图题通常占图像高度的5-15%
        # 可能在顶部或底部
        
        # 检查底部10%的区域
        bottom_region = image[int(h * 0.9):, :]
        bottom_text = OCRProcessor.extract_text(bottom_region)
        
        if len(bottom_text) > 10:  # 有足够的文本
            return (0, int(h * 0.9), w, int(h * 0.1))
        
        # 检查顶部10%的区域
        top_region = image[:int(h * 0.1), :]
        top_text = OCRProcessor.extract_text(top_region)
        
        if len(top_text) > 10:
            return (0, 0, w, int(h * 0.1))
        
        return None
    
    @staticmethod
    def extract_caption(image: np.ndarray) -> str:
        """
        提取图题
        
        Returns:
            图题文本
        """
        caption_region = CaptionExtractor.extract_caption_region(image)
        
        if caption_region is None:
            return ""
        
        x, y, w, h = caption_region
        caption_area = image[y:y+h, x:x+w]
        
        caption_text = OCRProcessor.extract_text(caption_area)
        
        # 清理文本
        caption_text = caption_text.strip()
        
        # 移除常见的前缀 (Figure, Fig, etc.)
        import re
        caption_text = re.sub(r'^(Figure|Fig|Figure\s+\d+[.:]?\s*)', '', caption_text, flags=re.IGNORECASE)
        
        return caption_text.strip()


class LegendAnalyzer:
    """图例分析器"""
    
    @staticmethod
    def detect_legend_region(image: np.ndarray) -> Optional[Tuple[int, int, int, int]]:
        """
        检测图例所在的区域
        图例通常在图表的角落（右上、右下、左上或左下）
        """
        h, w = image.shape[:2]
        
        # 定义可能的图例区域（角落）
        corner_regions = [
            (int(w * 0.6), 0, w, int(h * 0.3)),              # 右上
            (int(w * 0.6), int(h * 0.7), w, h),              # 右下
            (0, 0, int(w * 0.4), int(h * 0.3)),              # 左上
            (0, int(h * 0.7), int(w * 0.4), h),              # 左下
        ]
        
        # 寻找文本最多的区域作为图例
        max_text_region = None
        max_text_length = 0
        
        for x, y, x2, y2 in corner_regions:
            region = image[y:y2, x:x2]
            if region.size > 0:
                text = OCRProcessor.extract_text(region)
                if len(text) > max_text_length:
                    max_text_length = len(text)
                    max_text_region = (x, y, x2-x, y2-y)
        
        # 只有当检测到足够的文本才返回
        if max_text_length > 20:
            return max_text_region
        
        return None
    
    @staticmethod
    def extract_legend_items(image: np.ndarray) -> List[str]:
        """
        提取图例项
        
        Returns:
            图例项列表
        """
        legend_region = LegendAnalyzer.detect_legend_region(image)
        
        if legend_region is None:
            return []
        
        x, y, w, h = legend_region
        legend_area = image[y:y+h, x:x+w]
        
        # 提取文本
        text = OCRProcessor.extract_text(legend_area)
        
        # 分割成多行
        lines = [line.strip() for line in text.split('\n') if line.strip()]
        
        # 过滤短行（可能是噪声）
        legend_items = [line for line in lines if len(line) > 3]
        
        return legend_items[:10]  # 最多10项


class AxisLabelAnalyzer:
    """坐标轴标签分析器"""
    
    @staticmethod
    def extract_all_axis_labels(image: np.ndarray) -> Dict[str, str]:
        """
        提取所有坐标轴标签
        
        Returns:
            {'x': '...', 'y': '...', ...}
        """
        h, w = image.shape[:2]
        
        labels = {}
        
        # 查找X轴标签（通常在底部）
        x_region = image[int(h * 0.85):, :]
        x_label = OCRProcessor.extract_text(x_region).strip()
        if x_label:
            # 提取第一行或最长的文本
            x_lines = x_label.split('\n')
            x_label = max(x_lines, key=len) if x_lines else ""
            if x_label:
                labels['x'] = x_label
        
        # 查找Y轴标签（通常在左侧）
        y_region = image[:, :int(w * 0.15)]
        y_label = OCRProcessor.extract_text(y_region).strip()
        if y_label:
            # 提取最长的连续文本
            y_lines = y_label.split('\n')
            y_label = max(y_lines, key=len) if y_lines else ""
            if y_label:
                labels['y'] = y_label
        
        return labels


class FigureTypeClassifier:
    """图表类型分类器"""
    
    @staticmethod
    def classify(image: np.ndarray) -> Tuple[FigureType, float]:
        """
        分类图表类型
        
        Returns:
            (figure_type, confidence)
        """
        h, w = image.shape[:2]
        
        # 转为灰度图
        if len(image.shape) == 3:
            gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        else:
            gray = image
        
        # 提取特征
        features = FigureTypeClassifier._extract_features(gray)
        
        # 基于特征进行分类
        figure_type, confidence = FigureTypeClassifier._classify_by_features(features)
        
        return figure_type, confidence
    
    @staticmethod
    def _extract_features(image: np.ndarray) -> Dict[str, float]:
        """提取图像特征"""
        h, w = image.shape[:2]
        
        features = {}
        
        # 1. 边缘密度
        edges = cv2.Canny(image, 100, 200)
        features['edge_density'] = np.sum(edges > 0) / (h * w)
        
        # 2. 对比度
        features['contrast'] = image.std()
        
        # 3. 细节程度（高频内容）
        laplacian = cv2.Laplacian(image, cv2.CV_64F)
        features['detail'] = np.var(laplacian)
        
        # 4. 圆形内容（用于检测显微镜图像）
        circles = cv2.HoughCircles(image, cv2.HOUGH_GRADIENT, 1, 20)
        features['circles'] = len(circles[0]) if circles is not None else 0
        
        # 5. 直线内容（用于检测图表）
        lines = cv2.HoughLinesP(edges, 1, np.pi/180, 50, minLineLength=50, maxLineGap=10)
        features['lines'] = len(lines) if lines is not None else 0
        
        # 6. 颜色丰富度（如果是彩色图）
        if len(image.shape) == 3:
            hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
            features['color_variance'] = np.var(hsv[:, :, 0])  # Hue variance
        else:
            features['color_variance'] = 0
        
        return features
    
    @staticmethod
    def _classify_by_features(features: Dict[str, float]) -> Tuple[FigureType, float]:
        """基于特征进行分类"""
        
        edge_density = features['edge_density']
        contrast = features['contrast']
        detail = features['detail']
        circles = features['circles']
        lines = features['lines']
        color_var = features['color_variance']
        
        # 简单的分类规则
        
        # 显微镜图像：有圆形、高细节、低线条
        if circles > 5 and detail > 1000:
            return FigureType.MICROSCOPY, 0.8
        
        # 图表：高线条密度、低细节
        if lines > 20 and edge_density > 0.1:
            return FigureType.CHART, 0.85
        
        # 光谱图：高频率的规则模式
        if detail > 5000 and lines < 10:
            return FigureType.SPECTRUM, 0.75
        
        # 结构图：中等线条、清晰的几何形状
        if 10 <= lines <= 30 and edge_density > 0.05:
            return FigureType.DIAGRAM, 0.7
        
        # 照片：低边缘密度、高对比度
        if edge_density < 0.05 and contrast > 50:
            return FigureType.PHOTOGRAPH, 0.75
        
        # 默认
        return FigureType.OTHER, 0.5


class ImageAnalyzer:
    """主图片分析器类"""
    
    def __init__(self, debug: bool = False):
        """
        初始化分析器
        
        Args:
            debug: 是否启用调试模式
        """
        self.debug = debug
    
    def analyze(
        self,
        image_path: str,
        extract_caption: bool = True,
        extract_legend: bool = True,
        extract_axis_labels: bool = True
    ) -> FigureAnalysisResult:
        """
        分析图片
        
        Args:
            image_path: 图像文件路径
            extract_caption: 是否提取图题
            extract_legend: 是否提取图例
            extract_axis_labels: 是否提取轴标签
            
        Returns:
            FigureAnalysisResult
        """
        try:
            # 1. 加载图像
            image = cv2.imread(image_path)
            if image is None:
                return FigureAnalysisResult(
                    success=False,
                    error_message=f"Failed to load image: {image_path}"
                )
            
            # 2. 分类图表类型
            figure_type, type_confidence = FigureTypeClassifier.classify(image)
            
            # 3. 提取全文文本
            all_text = OCRProcessor.extract_text(image)
            
            # 4. 提取图题
            caption = ""
            if extract_caption:
                caption = CaptionExtractor.extract_caption(image)
            
            # 5. 提取图例
            legend_items = []
            if extract_legend:
                legend_items = LegendAnalyzer.extract_legend_items(image)
            
            # 6. 提取轴标签
            axis_labels = {}
            if extract_axis_labels:
                axis_labels = AxisLabelAnalyzer.extract_all_axis_labels(image)
            
            # 7. 提取关键发现（通过文本分析）
            key_findings = self._extract_key_findings(all_text)
            
            # 8. 计算综合置信度
            confidence = self._calculate_confidence(
                type_confidence,
                len(caption) > 0,
                len(legend_items) > 0,
                len(axis_labels) > 0
            )
            
            # 返回结果
            return FigureAnalysisResult(
                success=True,
                figure_type=figure_type,
                figure_type_str=figure_type.value,
                caption=caption,
                title="",  # 从caption中提取
                key_findings=key_findings,
                has_legends=len(legend_items) > 0,
                legend_items=legend_items,
                has_table=self._detect_table(image),
                axis_labels=axis_labels,
                structured_data={
                    'legend': legend_items,
                    'axis_labels': axis_labels,
                    'figure_type': figure_type.value
                },
                confidence=confidence,
                ocr_text=all_text,
                metadata={
                    'image_size': image.shape,
                    'type_confidence': type_confidence
                }
            )
        
        except Exception as e:
            logger.exception(f"Error analyzing image: {e}")
            return FigureAnalysisResult(
                success=False,
                error_message=f"Analysis error: {str(e)}"
            )
    
    @staticmethod
    def _extract_key_findings(text: str) -> List[str]:
        """从文本中提取关键发现"""
        if not text:
            return []
        
        findings = []
        
        # 简单的启发式方法：查找包含数字或百分号的句子
        sentences = text.split('.')
        
        for sentence in sentences:
            sentence = sentence.strip()
            # 检查是否包含数字或百分号
            if any(char.isdigit() for char in sentence) or '%' in sentence:
                if len(sentence) > 20:  # 足够长
                    findings.append(sentence)
        
        return findings[:5]  # 最多5项
    
    @staticmethod
    def _detect_table(image: np.ndarray) -> bool:
        """检测图像中是否有表格"""
        h, w = image.shape[:2]
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY) if len(image.shape) == 3 else image
        
        # 检测水平和竖直线
        edges = cv2.Canny(gray, 100, 200)
        
        # 检测水平线
        hlines = cv2.HoughLinesP(edges, 1, np.pi/180, 30, minLineLength=int(w*0.5), maxLineGap=10)
        h_count = len(hlines) if hlines is not None else 0
        
        # 检测竖直线
        vlines = cv2.HoughLinesP(edges, 1, np.pi/180, 30, minLineLength=int(h*0.3), maxLineGap=10)
        v_count = len(vlines) if vlines is not None else 0
        
        # 表格通常有很多交叉的线
        return h_count > 5 and v_count > 5
    
    @staticmethod
    def _calculate_confidence(
        type_confidence: float,
        has_caption: bool,
        has_legend: bool,
        has_axis_labels: bool
    ) -> float:
        """计算综合置信度"""
        confidence = type_confidence * 0.5  # 类型识别占50%
        
        # 其他特征
        if has_caption:
            confidence += 0.15
        if has_legend:
            confidence += 0.15
        if has_axis_labels:
            confidence += 0.2
        
        return min(1.0, confidence)
