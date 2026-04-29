"""
Metric Parser REST API 端点
"""

from fastapi import APIRouter, File, UploadFile, Form, HTTPException
from typing import Optional, List
import logging
import json

from backend.mcp.metric_parser import MetricParser

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/tools", tags=["metric-parser"])

# 全局解析器实例
_parser = MetricParser(debug=False)


@router.post("/parse-metrics-from-data")
async def parse_metrics_from_data(
    x_data: str = Form(...),           # JSON 格式 [1, 2, 3, ...]
    y_data: str = Form(...),           # JSON 格式
    chart_type: str = Form("unknown"),
    x_label: str = Form(""),
    y_label: str = Form(""),
    context: str = Form("")
):
    """
    从数据点提取指标
    
    Args:
        x_data: X轴数据 (JSON 数组)
        y_data: Y轴数据 (JSON 数组)
        chart_type: 图表类型
        x_label: X轴标签
        y_label: Y轴标签
        context: 上下文信息
    
    Returns:
        提取的指标
    """
    try:
        # 解析 JSON 数据
        x_data = json.loads(x_data)
        y_data = json.loads(y_data)
        
        # 验证数据
        if not isinstance(x_data, list) or not isinstance(y_data, list):
            raise ValueError("x_data and y_data must be JSON arrays")
        
        # 提取指标
        result = _parser.parse_chart_data(
            x_data=x_data,
            y_data=y_data,
            chart_type=chart_type,
            x_label=x_label,
            y_label=y_label,
            context=context
        )
        
        return result.to_dict()
    
    except ValueError as e:
        logger.exception(f"Invalid data format: {e}")
        raise HTTPException(
            status_code=400,
            detail=f"Invalid data format: {str(e)}"
        )
    except Exception as e:
        logger.exception(f"Error parsing metrics: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Metric parsing failed: {str(e)}"
        )


@router.post("/parse-metrics-from-text")
async def parse_metrics_from_text(
    text: str = Form(...),
    context: str = Form("")
):
    """
    从 OCR 文本提取指标
    
    Args:
        text: OCR 识别的文本内容
        context: 上下文信息
    
    Returns:
        提取的指标
    """
    try:
        if not text or len(text.strip()) == 0:
            raise ValueError("Text content cannot be empty")
        
        result = _parser.parse_text_content(text, context)
        return result.to_dict()
    
    except ValueError as e:
        logger.exception(f"Invalid text: {e}")
        raise HTTPException(
            status_code=400,
            detail=f"Invalid text: {str(e)}"
        )
    except Exception as e:
        logger.exception(f"Error parsing text: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Text metric parsing failed: {str(e)}"
        )


@router.post("/parse-metrics-combined")
async def parse_metrics_combined(
    x_data: Optional[str] = Form(None),
    y_data: Optional[str] = Form(None),
    chart_type: str = Form("unknown"),
    x_label: str = Form(""),
    y_label: str = Form(""),
    text: str = Form(""),
    context: str = Form("")
):
    """
    综合解析图表和文本数据
    
    Args:
        x_data: X轴数据 (JSON, 可选)
        y_data: Y轴数据 (JSON, 可选)
        chart_type: 图表类型
        x_label: X轴标签
        y_label: Y轴标签
        text: OCR 文本内容
        context: 上下文信息
    
    Returns:
        综合指标
    """
    try:
        chart_data = None
        
        # 解析图表数据 (如果提供)
        if x_data and y_data:
            try:
                x_data_list = json.loads(x_data)
                y_data_list = json.loads(y_data)
                chart_data = {
                    "x_data": x_data_list,
                    "y_data": y_data_list,
                    "chart_type": chart_type,
                    "x_label": x_label,
                    "y_label": y_label
                }
            except json.JSONDecodeError:
                logger.warning("Failed to parse chart data JSON")
        
        # 综合解析
        result = _parser.parse_combined(chart_data, text, context)
        return result.to_dict()
    
    except Exception as e:
        logger.exception(f"Error in combined parsing: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Combined metric parsing failed: {str(e)}"
        )


@router.post("/extract-cycling-metrics")
async def extract_cycling_metrics(
    cycle_numbers: str = Form(...),    # JSON 数组
    capacities: str = Form(...),       # JSON 数组
    capacity_unit: str = Form("mAh/g")
):
    """
    从循环曲线提取循环指标
    
    Args:
        cycle_numbers: 循环数 (JSON 数组)
        capacities: 容量值 (JSON 数组)
        capacity_unit: 容量单位
    
    Returns:
        循环指标
    """
    try:
        cycle_numbers = json.loads(cycle_numbers)
        capacities = json.loads(capacities)
        
        if len(cycle_numbers) != len(capacities):
            raise ValueError("cycle_numbers and capacities arrays must have same length")
        
        result = _parser.parse_chart_data(
            x_data=cycle_numbers,
            y_data=capacities,
            chart_type="cycling_curve",
            x_label="Cycle Number",
            y_label=f"Capacity ({capacity_unit})"
        )
        
        return result.to_dict()
    
    except (json.JSONDecodeError, ValueError) as e:
        logger.exception(f"Invalid input: {e}")
        raise HTTPException(
            status_code=400,
            detail=f"Invalid input: {str(e)}"
        )
    except Exception as e:
        logger.exception(f"Error extracting cycling metrics: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Cycling metrics extraction failed: {str(e)}"
        )


@router.post("/extract-impedance-metrics")
async def extract_impedance_metrics(
    real_impedance: str = Form(...),   # JSON 数组
    imag_impedance: str = Form(...),   # JSON 数组
    impedance_unit: str = Form("Ohm")
):
    """
    从阻抗谱提取阻抗指标
    
    Args:
        real_impedance: 实部阻抗 (JSON 数组)
        imag_impedance: 虚部阻抗 (JSON 数组)
        impedance_unit: 阻抗单位
    
    Returns:
        阻抗指标
    """
    try:
        real_impedance = json.loads(real_impedance)
        imag_impedance = json.loads(imag_impedance)
        
        if len(real_impedance) != len(imag_impedance):
            raise ValueError("real_impedance and imag_impedance arrays must have same length")
        
        result = _parser.parse_chart_data(
            x_data=real_impedance,
            y_data=imag_impedance,
            chart_type="impedance_spectrum",
            x_label=f"Real Impedance ({impedance_unit})",
            y_label=f"Imaginary Impedance ({impedance_unit})"
        )
        
        return result.to_dict()
    
    except (json.JSONDecodeError, ValueError) as e:
        logger.exception(f"Invalid input: {e}")
        raise HTTPException(
            status_code=400,
            detail=f"Invalid input: {str(e)}"
        )
    except Exception as e:
        logger.exception(f"Error extracting impedance metrics: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Impedance metrics extraction failed: {str(e)}"
        )


@router.get("/health")
async def health_check():
    """健康检查"""
    return {
        "status": "ok",
        "service": "metric-parser",
        "version": "1.0.0"
    }
