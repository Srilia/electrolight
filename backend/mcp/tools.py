"""
MCP 工具集成 - 与LangChain集成用于Agent调用
"""

from langchain.tools import tool
from pathlib import Path
import json
import logging
from typing import Optional

from backend.mcp.chart_extractor import ChartExtractor

logger = logging.getLogger(__name__)


# 初始化提取器（可以在应用启动时做）
_chart_extractor = None

def get_chart_extractor():
    """获取或创建ChartExtractor实例"""
    global _chart_extractor
    if _chart_extractor is None:
        _chart_extractor = ChartExtractor(debug=False)
    return _chart_extractor


@tool
def extract_cycling_curve_data(
    image_path: str,
    x_label: Optional[str] = None,
    y_label: Optional[str] = None
) -> dict:
    """
    从循环曲线图中提取X/Y数据
    
    这个工具自动从电池测试的循环曲线图中提取数据坐标，
    支持自动轴线检测、刻度识别和坐标转换。
    
    Args:
        image_path: 图像文件路径
        x_label: X轴标签（可选）
        y_label: Y轴标签（可选）
    
    Returns:
        包含提取数据和元数据的字典
        
    Examples:
        >>> result = extract_cycling_curve_data("chart.png")
        >>> if result['success']:
        ...     print(f"Extracted {len(result['x_values'])} data points")
    """
    extractor = get_chart_extractor()
    result = extractor.extract(
        image_path,
        chart_type="cycling_curve",
        x_label=x_label,
        y_label=y_label
    )
    return result.to_dict()


@tool
def extract_rate_capability_data(
    image_path: str,
    x_label: Optional[str] = None,
    y_label: Optional[str] = None
) -> dict:
    """
    从倍率性能曲线图中提取数据
    
    该工具用于提取倍率能力测试的数据，
    通常X轴为电流倍率（C-rate），Y轴为容量或效率。
    
    Args:
        image_path: 图像文件路径
        x_label: X轴标签（可选）
        y_label: Y轴标签（可选）
    
    Returns:
        包含提取数据和元数据的字典
    """
    extractor = get_chart_extractor()
    result = extractor.extract(
        image_path,
        chart_type="rate_capability",
        x_label=x_label or "C-rate (C)",
        y_label=y_label or "Capacity Retention (%)"
    )
    return result.to_dict()


@tool
def extract_impedance_spectrum_data(
    image_path: str,
    x_label: Optional[str] = None,
    y_label: Optional[str] = None
) -> dict:
    """
    从阻抗谱（EIS）图中提取数据
    
    该工具用于从电化学阻抗谱（EIS）图中提取Nyquist曲线数据。
    
    Args:
        image_path: 图像文件路径
        x_label: X轴标签（可选）
        y_label: Y轴标签（可选）
    
    Returns:
        包含提取数据和元数据的字典
    """
    extractor = get_chart_extractor()
    result = extractor.extract(
        image_path,
        chart_type="impedance_spectrum",
        x_label=x_label or "Real Impedance (Ohm)",
        y_label=y_label or "-Imaginary Impedance (Ohm)"
    )
    return result.to_dict()


@tool
def extract_chart_data(
    image_path: str,
    chart_type: str = "cycling_curve",
    x_label: Optional[str] = None,
    y_label: Optional[str] = None
) -> dict:
    """
    通用图表数据提取工具
    
    从各种类型的科学图表中自动提取X/Y坐标数据。
    支持多种图表类型和自动坐标系转换。
    
    Args:
        image_path: 图像文件路径
        chart_type: 图表类型，支持：
            - "cycling_curve": 循环性能曲线
            - "rate_capability": 倍率能力
            - "impedance_spectrum": 阻抗谱
            - "generic": 通用图表
        x_label: X轴标签（可选，用于自动检测的结果）
        y_label: Y轴标签（可选，用于自动检测的结果）
    
    Returns:
        dict: 提取结果
        {
            "success": bool,
            "x_values": list,
            "y_values": list,
            "x_unit": str,
            "y_unit": str,
            "x_label": str,
            "y_label": str,
            "confidence": float,
            "chart_metadata": dict,
            "error_message": str (如果失败)
        }
    
    Examples:
        >>> result = extract_chart_data("test_chart.png", "cycling_curve")
        >>> if result['success']:
        ...     x = result['x_values']
        ...     y = result['y_values']
        ...     print(f"X: {x[0]} {result['x_unit']}")
    """
    extractor = get_chart_extractor()
    result = extractor.extract(
        image_path,
        chart_type=chart_type,
        x_label=x_label,
        y_label=y_label
    )
    return result.to_dict()


# 工具列表
CHART_TOOLS = [
    extract_chart_data,
    extract_cycling_curve_data,
    extract_rate_capability_data,
    extract_impedance_spectrum_data
]


def get_tools():
    """获取所有可用的工具"""
    return CHART_TOOLS
