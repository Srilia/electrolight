"""
Image Analyzer MCP 工具集成 - LangChain工具定义
"""

from langchain.tools import tool
from typing import Optional

from backend.mcp.image_analyzer import ImageAnalyzer

# 全局分析器实例
_analyzer = None

def get_analyzer():
    """获取或创建ImageAnalyzer实例"""
    global _analyzer
    if _analyzer is None:
        _analyzer = ImageAnalyzer(debug=False)
    return _analyzer


@tool
def analyze_figure(
    image_path: str,
    extract_caption: bool = True,
    extract_legend: bool = True,
    extract_axis_labels: bool = True
) -> dict:
    """
    分析论文中的图表和图像
    
    这个工具用于分析图片内容，提取元信息如：
    - 图表类型识别 (chart, microscopy, spectrum, etc.)
    - 图题 (Figure Caption) OCR识别
    - 图例识别和解析
    - 坐标轴标签识别
    - 关键发现提取
    
    Args:
        image_path: 图像文件路径
        extract_caption: 是否提取图题 (默认True)
        extract_legend: 是否提取图例 (默认True)
        extract_axis_labels: 是否提取轴标签 (默认True)
    
    Returns:
        包含分析结果的字典
        {
            "success": bool,
            "figure_type": str,  # chart, microscopy, spectrum, etc.
            "caption": str,
            "legend_items": list,
            "axis_labels": dict,
            "key_findings": list,
            "confidence": float (0-1),
            "error_message": str (如果失败)
        }
    
    Examples:
        >>> result = analyze_figure("paper_fig3.png")
        >>> if result['success']:
        ...     print(f"Figure type: {result['figure_type']}")
        ...     print(f"Caption: {result['caption']}")
        ...     print(f"Legend: {result['legend_items']}")
    """
    analyzer = get_analyzer()
    result = analyzer.analyze(
        image_path,
        extract_caption=extract_caption,
        extract_legend=extract_legend,
        extract_axis_labels=extract_axis_labels
    )
    return result.to_dict()


@tool
def extract_figure_caption(image_path: str) -> dict:
    """
    提取图表的标题/图题
    
    从图像底部或顶部提取图题文本。
    
    Args:
        image_path: 图像文件路径
    
    Returns:
        {
            "success": bool,
            "caption": str,
            "confidence": float
        }
    """
    analyzer = get_analyzer()
    result = analyzer.analyze(
        image_path,
        extract_caption=True,
        extract_legend=False,
        extract_axis_labels=False
    )
    return {
        "success": result.success,
        "caption": result.caption,
        "confidence": result.confidence,
        "error_message": result.error_message
    }


@tool
def extract_figure_legend(image_path: str) -> dict:
    """
    提取图表的图例
    
    识别并提取图表中的图例项。
    
    Args:
        image_path: 图像文件路径
    
    Returns:
        {
            "success": bool,
            "legend_items": list,
            "has_legend": bool,
            "confidence": float
        }
    """
    analyzer = get_analyzer()
    result = analyzer.analyze(
        image_path,
        extract_caption=False,
        extract_legend=True,
        extract_axis_labels=False
    )
    return {
        "success": result.success,
        "legend_items": result.legend_items,
        "has_legend": result.has_legends,
        "confidence": result.confidence,
        "error_message": result.error_message
    }


@tool
def identify_figure_type(image_path: str) -> dict:
    """
    识别图表/图像类型
    
    自动识别图像类型：
    - chart: 图表 (line, bar, scatter等)
    - microscopy: 显微镜图像
    - spectrum: 光谱图
    - structure: 结构示意图
    - photograph: 照片
    - table: 表格
    - diagram: 示意图
    - other: 其他
    
    Args:
        image_path: 图像文件路径
    
    Returns:
        {
            "success": bool,
            "figure_type": str,
            "confidence": float,
            "error_message": str
        }
    """
    analyzer = get_analyzer()
    result = analyzer.analyze(
        image_path,
        extract_caption=False,
        extract_legend=False,
        extract_axis_labels=False
    )
    return {
        "success": result.success,
        "figure_type": result.figure_type_str,
        "confidence": result.confidence,
        "error_message": result.error_message
    }


# 工具列表
IMAGE_ANALYSIS_TOOLS = [
    analyze_figure,
    extract_figure_caption,
    extract_figure_legend,
    identify_figure_type
]


def get_tools():
    """获取所有可用的工具"""
    return IMAGE_ANALYSIS_TOOLS
