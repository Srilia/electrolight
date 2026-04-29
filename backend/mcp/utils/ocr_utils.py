"""
OCR和文本处理工具 - 用于识别图表中的数字和标签
"""

import re
from typing import List, Tuple, Optional, Dict
import logging
import numpy as np

logger = logging.getLogger(__name__)

try:
    import pytesseract
    TESSERACT_AVAILABLE = True
except ImportError:
    TESSERACT_AVAILABLE = False
    logger.warning("pytesseract not available, OCR features will be limited")


class OCRProcessor:
    """OCR处理类"""
    
    @staticmethod
    def extract_text(image: np.ndarray) -> str:
        """
        从图像中提取文本
        
        Args:
            image: numpy array 图像
            
        Returns:
            识别出的文本
        """
        if not TESSERACT_AVAILABLE:
            logger.warning("Tesseract not available")
            return ""
        
        try:
            # Tesseract需要8位单通道或24位三通道图像
            if len(image.shape) == 2:
                text = pytesseract.image_to_string(image)
            else:
                text = pytesseract.image_to_string(image)
            return text.strip()
        except Exception as e:
            logger.error(f"OCR error: {e}")
            return ""
    
    @staticmethod
    def extract_numbers(image: np.ndarray) -> List[str]:
        """
        从图像中提取所有数字
        
        Returns:
            识别到的数字列表
        """
        text = OCRProcessor.extract_text(image)
        # 提取所有数字（整数和小数）
        numbers = re.findall(r'-?\d+\.?\d*', text)
        return numbers
    
    @staticmethod
    def extract_text_with_position(image: np.ndarray) -> List[Dict]:
        """
        提取文本及其位置信息
        
        Returns:
            [{'text': '...', 'x': ..., 'y': ..., 'confidence': ...}, ...]
        """
        if not TESSERACT_AVAILABLE:
            return []
        
        try:
            data = pytesseract.image_to_data(image, output_type=pytesseract.Output.DICT)
            
            results = []
            for i in range(len(data['text'])):
                text = data['text'][i].strip()
                if text:  # 只保留非空文本
                    results.append({
                        'text': text,
                        'x': data['left'][i],
                        'y': data['top'][i],
                        'width': data['width'][i],
                        'height': data['height'][i],
                        'confidence': data['conf'][i]
                    })
            
            return results
        except Exception as e:
            logger.error(f"Text extraction with position error: {e}")
            return []


class NumberParser:
    """数字解析类"""
    
    @staticmethod
    def parse_number(text: str) -> Optional[float]:
        """
        解析数字文本
        
        Args:
            text: 文本字符串
            
        Returns:
            解析到的数字或None
        """
        # 移除空格和特殊字符
        text = text.strip()
        
        # 处理科学记数法
        scientific_pattern = r'([+-]?\d+\.?\d*)[eE]([+-]?\d+)'
        match = re.search(scientific_pattern, text)
        if match:
            try:
                return float(match.group(0))
            except:
                pass
        
        # 处理普通数字
        number_pattern = r'[+-]?\d+\.?\d*'
        match = re.search(number_pattern, text)
        if match:
            try:
                return float(match.group(0))
            except:
                pass
        
        return None
    
    @staticmethod
    def extract_numbers_from_text(text: str) -> List[float]:
        """从文本中提取所有数字"""
        # 科学记数法
        scientific = re.findall(r'([+-]?\d+\.?\d*)[eE]([+-]?\d+)', text)
        numbers = []
        for mantissa, exponent in scientific:
            try:
                num = float(f"{mantissa}e{exponent}")
                numbers.append(num)
            except:
                pass
        
        # 普通数字
        regular = re.findall(r'[+-]?\d+\.?\d*', text)
        for num_str in regular:
            try:
                num = float(num_str)
                if num not in numbers:  # 避免重复
                    numbers.append(num)
            except:
                pass
        
        return numbers
    
    @staticmethod
    def is_likely_number(text: str) -> bool:
        """检查文本是否可能是数字"""
        return bool(re.search(r'\d', text))
    
    @staticmethod
    def clean_ocr_number(text: str) -> Optional[str]:
        """
        清理OCR识别的数字文本（处理常见错误）
        
        常见OCR错误：
        - 'O'识别为'0'
        - '|'识别为'1'
        - 'l'识别为'1'
        """
        # 替换常见错误
        text = text.replace('O', '0')  # O -> 0
        text = text.replace('o', '0')  # o -> 0
        text = text.replace('|', '1')  # | -> 1
        text = text.replace('l', '1')  # l -> 1
        
        # 提取数字和小数点
        text = re.sub(r'[^0-9.\-+eE]', '', text)
        
        # 验证格式
        if re.match(r'^[+-]?(\d+\.?\d*|\d*\.\d+)([eE][+-]?\d+)?$', text):
            return text
        return None


class LabelExtractor:
    """标签提取类"""
    
    @staticmethod
    def extract_axis_labels(
        image: np.ndarray,
        axis_bounds: Tuple[int, int, int, int],
        position: str  # 'top', 'bottom', 'left', 'right'
    ) -> str:
        """
        从图像中提取坐标轴标签
        
        Args:
            image: 图像数组
            axis_bounds: 轴区域 (x_min, y_min, x_max, y_max)
            position: 轴的位置
            
        Returns:
            提取到的标签文本
        """
        x_min, y_min, x_max, y_max = axis_bounds
        h, w = image.shape[:2]
        
        if position == 'bottom':
            # 底部X轴标签
            crop = image[y_max:min(y_max + 100, h), x_min:x_max]
        elif position == 'left':
            # 左侧Y轴标签
            crop = image[y_min:y_max, max(0, x_min - 100):x_min]
        elif position == 'top':
            # 顶部标签（通常是图题）
            crop = image[max(0, y_min - 100):y_min, x_min:x_max]
        else:  # 'right'
            crop = image[y_min:y_max, x_max:min(x_max + 100, w)]
        
        if crop.size == 0:
            return ""
        
        return OCRProcessor.extract_text(crop)
    
    @staticmethod
    def parse_axis_label(label_text: str) -> Dict:
        """
        解析坐标轴标签，提取轴名称和单位
        
        Examples:
            "Cycle Number" -> {"name": "Cycle Number", "unit": ""}
            "Capacity (mAh/g)" -> {"name": "Capacity", "unit": "mAh/g"}
            "Voltage / V" -> {"name": "Voltage", "unit": "V"}
        """
        label_text = label_text.strip()
        
        # 模式1: "Name (Unit)"
        match = re.match(r'([^()]+)\s*\(([^)]+)\)', label_text)
        if match:
            return {
                'name': match.group(1).strip(),
                'unit': match.group(2).strip()
            }
        
        # 模式2: "Name / Unit"
        match = re.match(r'([^/]+)\s*/\s*(.+)', label_text)
        if match:
            return {
                'name': match.group(1).strip(),
                'unit': match.group(2).strip()
            }
        
        # 模式3: "Name, Unit" 或 "Name : Unit"
        for sep in [',', ':']:
            if sep in label_text:
                parts = label_text.split(sep)
                return {
                    'name': parts[0].strip(),
                    'unit': parts[1].strip() if len(parts) > 1 else ''
                }
        
        # 默认情况：没有单位
        return {
            'name': label_text,
            'unit': ''
        }


class TickExtractor:
    """坐标轴刻度提取类"""
    
    @staticmethod
    def extract_ticks(
        image: np.ndarray,
        axis_bounds: Tuple[int, int, int, int],
        axis_type: str  # 'x' or 'y'
    ) -> List[Tuple[float, str]]:
        """
        从坐标轴上提取刻度值
        
        Args:
            image: 图像数组
            axis_bounds: 轴区域 (x_min, y_min, x_max, y_max)
            axis_type: 'x' 或 'y'
            
        Returns:
            [(value, position_text), ...]
        """
        x_min, y_min, x_max, y_max = axis_bounds
        h, w = image.shape[:2]
        
        if axis_type == 'x':
            # 底部X轴刻度
            crop = image[y_max:min(y_max + 80, h), x_min:x_max]
        else:  # 'y'
            # 左侧Y轴刻度
            crop = image[y_min:y_max, max(0, x_min - 80):x_min]
        
        if crop.size == 0:
            return []
        
        # 提取所有文本及其位置
        text_data = OCRProcessor.extract_text_with_position(crop)
        
        results = []
        for item in text_data:
            text = item['text']
            # 只处理包含数字的文本
            if NumberParser.is_likely_number(text):
                cleaned = NumberParser.clean_ocr_number(text)
                if cleaned:
                    try:
                        value = float(cleaned)
                        position = item['x'] if axis_type == 'x' else item['y']
                        results.append((value, position, item['confidence']))
                    except:
                        pass
        
        # 按位置排序
        results.sort(key=lambda x: x[1])
        return [(v, p, c) for v, p, c in results]
