"""
Material Identifier REST API
提供电解质材料识别的 HTTP 接口
"""

from fastapi import APIRouter, HTTPException, Body
from typing import Optional, Dict, Any
import logging

from backend.mcp.material_identifier import MaterialIdentifier, MaterialCompositionResult

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/tools", tags=["material_identifier"])

# 初始化识别器
identifier = MaterialIdentifier(debug=False)


@router.post("/identify-material")
async def identify_material(
    text: str = Body(..., description="输入文本"),
    context: Optional[str] = Body(None, description="上下文信息")
) -> Dict[str, Any]:
    """
    识别文本中的电解质材料成分
    
    Args:
        text: 输入文本
        context: 上下文信息 (可选)
        
    Returns:
        包含识别结果的字典
    """
    try:
        if not text or not text.strip():
            raise HTTPException(status_code=400, detail="Text cannot be empty")
        
        result = identifier.identify_materials(text, context)
        
        return {
            "success": result.success,
            "data": result.to_dict(),
            "error": None
        }
    
    except Exception as e:
        logger.error(f"Error identifying materials: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/extract-solvents")
async def extract_solvents(
    text: str = Body(..., description="输入文本")
) -> Dict[str, Any]:
    """
    提取溶剂系统信息
    
    Args:
        text: 输入文本
        
    Returns:
        溶剂提取结果
    """
    try:
        if not text or not text.strip():
            raise HTTPException(status_code=400, detail="Text cannot be empty")
        
        result = identifier.extract_solvents(text)
        
        return {
            "success": result.success,
            "data": result.to_dict(),
            "error": None
        }
    
    except Exception as e:
        logger.error(f"Error extracting solvents: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/extract-lithium-salt")
async def extract_lithium_salt(
    text: str = Body(..., description="输入文本")
) -> Dict[str, Any]:
    """
    提取锂盐信息
    
    Args:
        text: 输入文本
        
    Returns:
        锂盐提取结果
    """
    try:
        if not text or not text.strip():
            raise HTTPException(status_code=400, detail="Text cannot be empty")
        
        result = identifier.extract_lithium_salt(text)
        
        return {
            "success": result.success,
            "data": result.to_dict(),
            "error": None
        }
    
    except Exception as e:
        logger.error(f"Error extracting lithium salt: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/extract-additives")
async def extract_additives(
    text: str = Body(..., description="输入文本")
) -> Dict[str, Any]:
    """
    提取添加剂信息
    
    Args:
        text: 输入文本
        
    Returns:
        添加剂提取结果
    """
    try:
        if not text or not text.strip():
            raise HTTPException(status_code=400, detail="Text cannot be empty")
        
        result = identifier.extract_additives(text)
        
        return {
            "success": result.success,
            "data": result.to_dict(),
            "error": None
        }
    
    except Exception as e:
        logger.error(f"Error extracting additives: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/extract-solid-electrolyte")
async def extract_solid_electrolyte(
    text: str = Body(..., description="输入文本")
) -> Dict[str, Any]:
    """
    提取固态电解质信息
    
    Args:
        text: 输入文本
        
    Returns:
        固态电解质提取结果
    """
    try:
        if not text or not text.strip():
            raise HTTPException(status_code=400, detail="Text cannot be empty")
        
        result = identifier.extract_solid_electrolytes(text)
        
        return {
            "success": result.success,
            "data": result.to_dict(),
            "error": None
        }
    
    except Exception as e:
        logger.error(f"Error extracting solid electrolyte: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/health")
async def health_check() -> Dict[str, str]:
    """
    健康检查端点
    
    Returns:
        健康状态信息
    """
    return {
        "status": "healthy",
        "service": "material_identifier",
        "version": "1.0"
    }
