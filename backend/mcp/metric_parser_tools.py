"""
Metric Parser - LangChain 工具集成
"""

from langchain.tools import tool
from typing import Dict, Any, List
from backend.mcp.metric_parser import MetricParser

# 全局解析器实例
_parser = MetricParser(debug=False)


@tool
def parse_chart_metrics(
    x_data: List[float],
    y_data: List[float],
    chart_type: str = "unknown",
    x_label: str = "",
    y_label: str = ""
) -> dict:
    """
    从图表数据提取性能指标
    
    Args:
        x_data: X轴数据点列表
        y_data: Y轴数据点列表
        chart_type: 图表类型 (cycling_curve, impedance_spectrum, rate_capability 等)
        x_label: X轴标签
        y_label: Y轴标签
    
    Returns:
        提取的指标字典
    """
    result = _parser.parse_chart_data(
        x_data, y_data, chart_type, x_label, y_label
    )
    return result.to_dict()


@tool
def parse_text_metrics(
    ocr_text: str,
    context: str = ""
) -> dict:
    """
    从 OCR 文本提取性能指标
    
    Args:
        ocr_text: 识别的文本内容
        context: 额外上下文信息
    
    Returns:
        提取的指标字典
    """
    result = _parser.parse_text_content(ocr_text, context)
    return result.to_dict()


@tool
def parse_combined_metrics(
    chart_data: Dict = None,
    text_content: str = "",
    context: str = ""
) -> dict:
    """
    综合解析图表和文本数据以提取指标
    
    Args:
        chart_data: 图表数据字典 {x_data, y_data, chart_type, labels}
        text_content: OCR 文本内容
        context: 额外上下文
    
    Returns:
        综合指标字典
    """
    result = _parser.parse_combined(chart_data, text_content, context)
    return result.to_dict()


@tool
def extract_cycling_metrics(
    cycle_numbers: List[float],
    capacities: List[float],
    capacity_unit: str = "mAh/g"
) -> dict:
    """
    从循环曲线数据提取循环性能指标
    
    Args:
        cycle_numbers: 循环数列表
        capacities: 容量列表
        capacity_unit: 容量单位
    
    Returns:
        循环性能指标字典
    """
    chart_data = {
        "x_data": cycle_numbers,
        "y_data": capacities,
        "chart_type": "cycling_curve",
        "y_label": f"Capacity ({capacity_unit})"
    }
    result = _parser.parse_chart_data(
        x_data=cycle_numbers,
        y_data=capacities,
        chart_type="cycling_curve",
        y_label=f"Capacity ({capacity_unit})"
    )
    return result.to_dict()


@tool
def extract_impedance_metrics(
    real_impedance: List[float],
    imag_impedance: List[float],
    impedance_unit: str = "Ohm"
) -> dict:
    """
    从阻抗谱 (Nyquist 图) 提取阻抗指标
    
    Args:
        real_impedance: 实部阻抗数据
        imag_impedance: 虚部阻抗数据
        impedance_unit: 阻抗单位
    
    Returns:
        阻抗指标字典
    """
    result = _parser.parse_chart_data(
        x_data=real_impedance,
        y_data=imag_impedance,
        chart_type="impedance_spectrum",
        x_label=f"Real Impedance ({impedance_unit})",
        y_label=f"Imaginary Impedance ({impedance_unit})"
    )
    return result.to_dict()
