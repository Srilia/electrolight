"""
指标提取工具 (Metric Parser)
从图表数据和分析结果中提取电池性能指标
"""

import numpy as np
import cv2
from typing import Dict, List, Tuple, Optional, Any
import logging
from dataclasses import dataclass, asdict
from enum import Enum

logger = logging.getLogger(__name__)


class MetricType(Enum):
    """指标类型枚举"""
    # 循环性能
    CYCLE_COUNT = "cycle_count"           # 循环数
    CAPACITY = "capacity"                 # 容量
    COULOMBIC_EFFICIENCY = "ce"           # 库伦效率
    RETENTION = "retention"               # 容量保留率
    
    # 电化学性能
    CONDUCTIVITY = "conductivity"         # 电导率
    IONIC_TRANSPORT = "ionic_transport"   # 离子迁移数
    ELECTROCHEMICAL_WINDOW = "ecw"        # 电化学窗口
    
    # 阻抗性能
    IMPEDANCE = "impedance"               # 阻抗
    INTERFACE_RESISTANCE = "interface_r"  # 界面阻抗
    CHARGE_TRANSFER_R = "ct_resistance"   # 电荷转移阻抗
    
    # 其他性能
    RATE_CAPABILITY = "rate_capability"   # 倍率性能
    ENERGY_DENSITY = "energy_density"     # 能量密度


@dataclass
class MetricValue:
    """单个指标数值"""
    metric_type: str                      # 指标类型
    value: float                          # 数值
    unit: str = ""                        # 单位
    condition: str = ""                   # 测试条件
    confidence: float = 0.8               # 置信度
    source: str = ""                      # 数据来源 (图表/文本)
    
    def to_dict(self) -> Dict:
        return asdict(self)


@dataclass
class MetricExtractionResult:
    """指标提取结果"""
    success: bool
    metrics: List[MetricValue] = None     # 提取的指标列表
    raw_data: Dict[str, Any] = None       # 原始数据
    analysis_metadata: Dict[str, Any] = None  # 分析元数据
    error_message: str = ""               # 错误信息
    
    def __post_init__(self):
        if self.metrics is None:
            self.metrics = []
        if self.raw_data is None:
            self.raw_data = {}
        if self.analysis_metadata is None:
            self.analysis_metadata = {}
    
    def to_dict(self) -> Dict:
        result = {
            "success": self.success,
            "metrics": [m.to_dict() for m in self.metrics],
            "raw_data": self.raw_data,
            "analysis_metadata": self.analysis_metadata,
            "error_message": self.error_message
        }
        return result


class CyclingPerformanceExtractor:
    """循环性能指标提取器"""
    
    def __init__(self):
        pass
    
    def extract_from_curve(
        self,
        x_data: List[float],
        y_data: List[float],
        x_label: str = "",
        y_label: str = ""
    ) -> List[MetricValue]:
        """
        从循环曲线提取指标
        
        Args:
            x_data: X轴数据 (通常是循环数)
            y_data: Y轴数据 (通常是容量)
            x_label: X轴标签
            y_label: Y轴标签
        
        Returns:
            提取的指标列表
        """
        metrics = []
        
        try:
            x_data = np.array(x_data, dtype=float)
            y_data = np.array(y_data, dtype=float)
            
            if len(x_data) == 0 or len(y_data) == 0:
                return metrics
            
            # 循环数
            cycle_count = int(np.max(x_data))
            if cycle_count > 0:
                metrics.append(MetricValue(
                    metric_type=MetricType.CYCLE_COUNT.value,
                    value=cycle_count,
                    unit="cycles",
                    condition=f"From curve, max X: {cycle_count}",
                    source="chart"
                ))
            
            # 初始容量
            if len(y_data) > 0:
                initial_capacity = y_data[0]
                metrics.append(MetricValue(
                    metric_type=MetricType.CAPACITY.value,
                    value=initial_capacity,
                    unit=self._infer_capacity_unit(y_label),
                    condition="Initial capacity",
                    source="chart"
                ))
            
            # 容量保留率
            if len(y_data) > 1:
                final_capacity = y_data[-1]
                retention = (final_capacity / initial_capacity * 100) if initial_capacity > 0 else 0
                metrics.append(MetricValue(
                    metric_type=MetricType.RETENTION.value,
                    value=retention,
                    unit="%",
                    condition=f"After {cycle_count} cycles",
                    source="chart"
                ))
            
            # 库伦效率 (如果数据显示充放电曲线)
            ce = self._estimate_coulombic_efficiency(y_data)
            if ce > 0:
                metrics.append(MetricValue(
                    metric_type=MetricType.COULOMBIC_EFFICIENCY.value,
                    value=ce,
                    unit="%",
                    condition="Estimated from curve shape",
                    confidence=0.6,
                    source="chart"
                ))
        
        except Exception as e:
            logger.exception(f"Error extracting cycling metrics: {e}")
        
        return metrics
    
    def _infer_capacity_unit(self, y_label: str) -> str:
        """推断容量单位"""
        y_label = y_label.lower()
        if "mah" in y_label:
            return "mAh"
        elif "ah" in y_label:
            return "Ah"
        elif "mah/g" in y_label:
            return "mAh/g"
        else:
            return "mAh/g"
    
    def _estimate_coulombic_efficiency(self, y_data: List[float]) -> float:
        """从曲线形状估计库伦效率"""
        if len(y_data) < 3:
            return 0
        
        y_data = np.array(y_data)
        
        # 如果容量保持相对稳定，效率较高
        variance = np.var(y_data[1:]) if len(y_data) > 1 else 0
        mean_val = np.mean(y_data)
        
        if mean_val > 0:
            cv = np.sqrt(variance) / mean_val  # 变异系数
            # CV 小 -> 效率高
            efficiency = max(95, min(99.5, 100 - cv * 50))
            return efficiency
        
        return 0


class ElectrochemicalMetricsExtractor:
    """电化学性能指标提取器"""
    
    def __init__(self):
        pass
    
    def extract_conductivity(self, ocr_text: str) -> Optional[MetricValue]:
        """
        从 OCR 文本中提取电导率
        预期格式: "1.23 mS/cm" 或 "conductivity: 1.23 mS/cm"
        """
        import re
        
        pattern = r"(?:conductivity|σ)\s*[:=]?\s*([\d.]+)\s*(mS/cm|S/cm|μS/cm)"
        matches = re.findall(pattern, ocr_text, re.IGNORECASE)
        
        if matches:
            value, unit = matches[0]
            return MetricValue(
                metric_type=MetricType.CONDUCTIVITY.value,
                value=float(value),
                unit=unit,
                source="text"
            )
        
        return None
    
    def extract_ionic_transport(self, ocr_text: str) -> Optional[MetricValue]:
        """
        从 OCR 文本中提取离子迁移数
        预期格式: "0.45" 或 "t+ = 0.45"
        """
        import re
        
        pattern = r"(?:t\+|ionic transport|transference)\s*[:=]?\s*([\d.]+)"
        matches = re.findall(pattern, ocr_text, re.IGNORECASE)
        
        if matches:
            return MetricValue(
                metric_type=MetricType.IONIC_TRANSPORT.value,
                value=float(matches[0]),
                unit="",
                source="text"
            )
        
        return None
    
    def extract_electrochemical_window(self, ocr_text: str) -> Optional[MetricValue]:
        """
        从 OCR 文本中提取电化学窗口
        预期格式: "0-5V" 或 "electrochemical window: 0-5 V"
        """
        import re
        
        pattern = r"(?:electrochemical window|window)\s*[:=]?\s*([\d.]+)\s*[-~]\s*([\d.]+)\s*V"
        matches = re.findall(pattern, ocr_text, re.IGNORECASE)
        
        if matches:
            v_min, v_max = matches[0]
            window = float(v_max) - float(v_min)
            return MetricValue(
                metric_type=MetricType.ELECTROCHEMICAL_WINDOW.value,
                value=window,
                unit="V",
                condition=f"{v_min}-{v_max}V",
                source="text"
            )
        
        return None


class ImpedanceMetricsExtractor:
    """阻抗性能指标提取器"""
    
    def __init__(self):
        pass
    
    def extract_from_spectrum(
        self,
        x_data: List[float],
        y_data: List[float],
        x_label: str = "",
        y_label: str = ""
    ) -> List[MetricValue]:
        """
        从阻抗谱 (Nyquist 图) 提取指标
        
        Args:
            x_data: 实部阻抗数据
            y_data: 虚部阻抗数据
        
        Returns:
            提取的指标列表
        """
        metrics = []
        
        try:
            x_data = np.array(x_data, dtype=float)
            y_data = np.array(y_data, dtype=float)
            
            if len(x_data) < 2:
                return metrics
            
            # 总阻抗 (最大实部)
            total_impedance = np.max(x_data)
            metrics.append(MetricValue(
                metric_type=MetricType.IMPEDANCE.value,
                value=total_impedance,
                unit=self._infer_impedance_unit(x_label),
                source="chart"
            ))
            
            # 圆弧直径 -> 电荷转移阻抗
            if len(x_data) > 2 and len(y_data) > 2:
                # 寻找最大圆弧
                max_radius = np.max(y_data)
                ct_resistance = max_radius * 2  # 直径
                
                if ct_resistance > 0:
                    metrics.append(MetricValue(
                        metric_type=MetricType.CHARGE_TRANSFER_R.value,
                        value=ct_resistance,
                        unit=self._infer_impedance_unit(x_label),
                        condition="From semicircle diameter",
                        source="chart"
                    ))
            
        except Exception as e:
            logger.exception(f"Error extracting impedance metrics: {e}")
        
        return metrics
    
    def _infer_impedance_unit(self, x_label: str) -> str:
        """推断阻抗单位"""
        x_label = x_label.lower()
        if "kohm" in x_label:
            return "kOhm"
        elif "mohm" in x_label:
            return "mOhm"
        else:
            return "Ohm"


class MetricParser:
    """主指标提取器类"""
    
    def __init__(self, debug: bool = False):
        self.debug = debug
        self.cycling_extractor = CyclingPerformanceExtractor()
        self.electrochemical_extractor = ElectrochemicalMetricsExtractor()
        self.impedance_extractor = ImpedanceMetricsExtractor()
    
    def parse_chart_data(
        self,
        x_data: List[float],
        y_data: List[float],
        chart_type: str = "unknown",
        x_label: str = "",
        y_label: str = "",
        context: str = ""
    ) -> MetricExtractionResult:
        """
        从图表数据提取指标
        
        Args:
            x_data: X轴数据
            y_data: Y轴数据
            chart_type: 图表类型 (cycling_curve, impedance_spectrum 等)
            x_label: X轴标签
            y_label: Y轴标签
            context: 额外上下文信息
        
        Returns:
            指标提取结果
        """
        metrics = []
        
        try:
            # 根据图表类型选择合适的提取器
            if chart_type in ["cycling", "cycling_curve", "capacity"]:
                metrics.extend(self.cycling_extractor.extract_from_curve(
                    x_data, y_data, x_label, y_label
                ))
            
            elif chart_type in ["impedance", "nyquist"]:
                metrics.extend(self.impedance_extractor.extract_from_spectrum(
                    x_data, y_data, x_label, y_label
                ))
            
            # 如果无法确定类型，尝试自动检测
            else:
                metrics.extend(self.cycling_extractor.extract_from_curve(
                    x_data, y_data, x_label, y_label
                ))
            
            if self.debug:
                logger.info(f"Extracted {len(metrics)} metrics from chart")
            
            return MetricExtractionResult(
                success=len(metrics) > 0,
                metrics=metrics,
                raw_data={
                    "x_data": x_data,
                    "y_data": y_data,
                    "chart_type": chart_type
                },
                analysis_metadata={
                    "x_label": x_label,
                    "y_label": y_label,
                    "context": context
                }
            )
        
        except Exception as e:
            logger.exception(f"Error parsing chart data: {e}")
            return MetricExtractionResult(
                success=False,
                error_message=str(e)
            )
    
    def parse_text_content(
        self,
        ocr_text: str,
        context: str = ""
    ) -> MetricExtractionResult:
        """
        从 OCR 文本提取指标
        
        Args:
            ocr_text: 识别的文本
            context: 额外上下文
        
        Returns:
            指标提取结果
        """
        metrics = []
        
        try:
            # 电导率
            cond = self.electrochemical_extractor.extract_conductivity(ocr_text)
            if cond:
                metrics.append(cond)
            
            # 离子迁移数
            it = self.electrochemical_extractor.extract_ionic_transport(ocr_text)
            if it:
                metrics.append(it)
            
            # 电化学窗口
            ecw = self.electrochemical_extractor.extract_electrochemical_window(ocr_text)
            if ecw:
                metrics.append(ecw)
            
            if self.debug:
                logger.info(f"Extracted {len(metrics)} metrics from text")
            
            return MetricExtractionResult(
                success=len(metrics) > 0,
                metrics=metrics,
                raw_data={"ocr_text": ocr_text},
                analysis_metadata={"context": context}
            )
        
        except Exception as e:
            logger.exception(f"Error parsing text content: {e}")
            return MetricExtractionResult(
                success=False,
                error_message=str(e)
            )
    
    def parse_combined(
        self,
        chart_data: Optional[Dict] = None,
        text_content: str = "",
        context: str = ""
    ) -> MetricExtractionResult:
        """
        综合解析 (图表数据 + 文本)
        
        Args:
            chart_data: 图表数据字典 {x_data, y_data, chart_type, labels}
            text_content: OCR 识别的文本
            context: 额外上下文
        
        Returns:
            综合指标提取结果
        """
        all_metrics = []
        
        try:
            # 处理图表数据
            if chart_data:
                result = self.parse_chart_data(
                    x_data=chart_data.get("x_data", []),
                    y_data=chart_data.get("y_data", []),
                    chart_type=chart_data.get("chart_type", "unknown"),
                    x_label=chart_data.get("x_label", ""),
                    y_label=chart_data.get("y_label", ""),
                    context=context
                )
                all_metrics.extend(result.metrics)
            
            # 处理文本
            if text_content:
                result = self.parse_text_content(text_content, context)
                all_metrics.extend(result.metrics)
            
            if self.debug:
                logger.info(f"Total extracted {len(all_metrics)} metrics")
            
            return MetricExtractionResult(
                success=len(all_metrics) > 0,
                metrics=all_metrics,
                analysis_metadata={"context": context}
            )
        
        except Exception as e:
            logger.exception(f"Error in combined parsing: {e}")
            return MetricExtractionResult(
                success=False,
                error_message=str(e)
            )
