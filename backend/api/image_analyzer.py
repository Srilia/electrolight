"""
图片分析工具API端点 - 提供REST接口给前端和外部调用
"""

from fastapi import APIRouter, UploadFile, File, HTTPException, Form
from typing import Optional
import tempfile
from pathlib import Path
import logging

from backend.mcp.image_analyzer import ImageAnalyzer

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/tools", tags=["image-analyzer"])

# 全局分析器实例
_analyzer = ImageAnalyzer(debug=False)


@router.post("/analyze-figure")
async def analyze_figure(
    file: UploadFile = File(...),
    context: str = Form(default="")
):
    """
    完整分析图表图像
    
    Args:
        file: 上传的图像文件（PNG、JPG等）
        context: 额外上下文信息（可选）
    
    Returns:
        完整分析结果JSON
    """
    try:
        # 保存临时文件
        with tempfile.NamedTemporaryFile(delete=False, suffix=".png") as tmp:
            content = await file.read()
            tmp.write(content)
            tmp_path = tmp.name
        
        try:
            # 执行分析
            result = _analyzer.analyze(tmp_path, context=context)
            return result.to_dict()
        finally:
            # 清理临时文件
            Path(tmp_path).unlink(missing_ok=True)
    
    except Exception as e:
        logger.exception(f"Error analyzing figure: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Figure analysis failed: {str(e)}"
        )


@router.post("/extract-caption")
async def extract_caption(file: UploadFile = File(...)):
    """
    提取图题（标题/描述文本）
    
    Args:
        file: 上传的图像文件
    
    Returns:
        提取的图题文本和置信度
    """
    try:
        # 保存临时文件
        with tempfile.NamedTemporaryFile(delete=False, suffix=".png") as tmp:
            content = await file.read()
            tmp.write(content)
            tmp_path = tmp.name
        
        try:
            # 执行分析
            result = _analyzer.analyze(tmp_path)
            return {
                "success": result.success,
                "caption": result.caption,
                "title": result.title,
                "confidence": result.confidence,
                "error": result.error_message
            }
        finally:
            # 清理临时文件
            Path(tmp_path).unlink(missing_ok=True)
    
    except Exception as e:
        logger.exception(f"Error extracting caption: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Caption extraction failed: {str(e)}"
        )


@router.post("/extract-legend")
async def extract_legend(file: UploadFile = File(...)):
    """
    提取图例信息
    
    Args:
        file: 上传的图像文件
    
    Returns:
        图例项列表和元数据
    """
    try:
        # 保存临时文件
        with tempfile.NamedTemporaryFile(delete=False, suffix=".png") as tmp:
            content = await file.read()
            tmp.write(content)
            tmp_path = tmp.name
        
        try:
            # 执行分析
            result = _analyzer.analyze(tmp_path)
            return {
                "success": result.success,
                "has_legend": result.has_legends,
                "legend_items": result.legend_items or [],
                "confidence": result.confidence,
                "error": result.error_message
            }
        finally:
            # 清理临时文件
            Path(tmp_path).unlink(missing_ok=True)
    
    except Exception as e:
        logger.exception(f"Error extracting legend: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Legend extraction failed: {str(e)}"
        )


@router.post("/identify-type")
async def identify_type(file: UploadFile = File(...)):
    """
    识别图表/图像类型
    
    Args:
        file: 上传的图像文件
    
    Returns:
        识别的图表类型和置信度
    """
    try:
        # 保存临时文件
        with tempfile.NamedTemporaryFile(delete=False, suffix=".png") as tmp:
            content = await file.read()
            tmp.write(content)
            tmp_path = tmp.name
        
        try:
            # 执行分析
            result = _analyzer.analyze(tmp_path)
            return {
                "success": result.success,
                "figure_type": result.figure_type_str,
                "confidence": result.confidence,
                "error": result.error_message
            }
        finally:
            # 清理临时文件
            Path(tmp_path).unlink(missing_ok=True)
    
    except Exception as e:
        logger.exception(f"Error identifying figure type: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Figure type identification failed: {str(e)}"
        )


@router.post("/analyze-figure-by-path")
async def analyze_figure_by_path(image_path: str, context: str = ""):
    """
    从指定路径分析图表图像
    
    Args:
        image_path: 图像文件完整路径
        context: 额外上下文信息（可选）
    
    Returns:
        完整分析结果JSON
    """
    try:
        # 验证文件存在
        if not Path(image_path).exists():
            raise HTTPException(
                status_code=404,
                detail=f"Image file not found: {image_path}"
            )
        
        # 执行分析
        result = _analyzer.analyze(image_path, context=context)
        return result.to_dict()
    
    except HTTPException:
        raise
    except Exception as e:
        logger.exception(f"Error analyzing figure: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Figure analysis failed: {str(e)}"
        )


@router.get("/health")
async def health_check():
    """健康检查"""
    return {
        "status": "ok",
        "service": "image-analyzer",
        "version": "1.0.0"
    }
