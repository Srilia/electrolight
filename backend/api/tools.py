"""
MCP工具API端点 - 提供REST接口给前端和外部调用
"""

from fastapi import APIRouter, UploadFile, File, Form, HTTPException
from typing import Optional
import tempfile
from pathlib import Path
import logging

from backend.mcp.chart_extractor import ChartExtractor

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/tools", tags=["tools"])

# 全局提取器实例
_extractor = ChartExtractor(debug=False)


@router.post("/extract-chart")
async def extract_chart(
    file: UploadFile = File(...),
    chart_type: str = Form(default="cycling_curve"),
    x_label: Optional[str] = Form(None),
    y_label: Optional[str] = Form(None)
):
    """
    从上传的图表提取数据
    
    Args:
        file: 上传的图表文件（PNG、JPG等）
        chart_type: 图表类型 (cycling_curve, rate_capability, impedance_spectrum)
        x_label: X轴标签（可选）
        y_label: Y轴标签（可选）
    
    Returns:
        提取结果JSON
    """
    try:
        # 保存临时文件
        with tempfile.NamedTemporaryFile(delete=False, suffix=".png") as tmp:
            content = await file.read()
            tmp.write(content)
            tmp_path = tmp.name
        
        try:
            # 提取数据
            result = _extractor.extract(
                tmp_path,
                chart_type=chart_type,
                x_label=x_label,
                y_label=y_label
            )
            return result.to_dict()
        finally:
            # 清理临时文件
            Path(tmp_path).unlink(missing_ok=True)
    
    except Exception as e:
        logger.exception(f"Error extracting chart: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Chart extraction failed: {str(e)}"
        )


@router.post("/extract-chart-by-path")
async def extract_chart_by_path(
    image_path: str,
    chart_type: str = "cycling_curve",
    x_label: Optional[str] = None,
    y_label: Optional[str] = None
):
    """
    从指定路径提取图表数据
    
    Args:
        image_path: 图像文件完整路径
        chart_type: 图表类型
        x_label: X轴标签（可选）
        y_label: Y轴标签（可选）
    
    Returns:
        提取结果JSON
    """
    try:
        # 验证文件存在
        if not Path(image_path).exists():
            raise HTTPException(
                status_code=404,
                detail=f"Image file not found: {image_path}"
            )
        
        # 提取数据
        result = _extractor.extract(
            image_path,
            chart_type=chart_type,
            x_label=x_label,
            y_label=y_label
        )
        return result.to_dict()
    
    except HTTPException:
        raise
    except Exception as e:
        logger.exception(f"Error extracting chart: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Chart extraction failed: {str(e)}"
        )


@router.get("/health")
async def health_check():
    """健康检查"""
    return {
        "status": "ok",
        "service": "chart-extractor",
        "version": "1.0.0"
    }
