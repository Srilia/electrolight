"""
Material Identifier LangChain Tools
为 LangChain Agent 提供的工具函数
"""

from langchain_core.tools import tool
from backend.mcp.material_identifier import MaterialIdentifier

identifier = MaterialIdentifier()


@tool
def identify_electrolyte_material(text: str, context: str = None) -> dict:
    """
    识别电解质材料成分
    
    从论文文本中自动识别和提取电解质材料体系和成分信息，包括：
    - 溶剂系统 (EC, DMC, EMC 等)
    - 锂盐 (LiPF6, LiBF4 等)
    - 添加剂 (VC, FEC 等)
    - 固态电解质类型
    
    Args:
        text: 输入文本内容
        context: 额外上下文信息 (可选)
        
    Returns:
        包含识别结果的字典，包含：
        - success: 识别是否成功
        - electrolyte_system: 电解质体系描述
        - components: 识别出的组件列表
        - confidence: 整体置信度
    """
    result = identifier.identify_materials(text, context)
    return result.to_dict()


@tool
def extract_solvents_from_text(text: str) -> dict:
    """
    从文本中提取溶剂信息
    
    识别并提取有机溶剂、离子液体或聚醚类溶剂的信息，包括：
    - 溶剂名称和缩写
    - 浓度信息 (wt%, vol%, M)
    - 识别置信度
    
    支持的溶剂类型：
    - 环状碳酸酯: EC, PC
    - 链状碳酸酯: DMC, EMC, DEC
    - 醚类: THF, DME
    - 其他: DMSO, AN
    
    Args:
        text: 输入文本
        
    Returns:
        包含溶剂提取结果的字典
    """
    result = identifier.extract_solvents(text)
    return result.to_dict()


@tool
def extract_lithium_salt_from_text(text: str) -> dict:
    """
    从文本中提取锂盐信息
    
    识别和提取锂盐类型及其浓度信息，包括：
    - 无机锂盐: LiPF6, LiBF4, LiClO4
    - 有机锂盐: LiTFSI, LiFSI
    - 浓度信息 (M, mol/L)
    
    Args:
        text: 输入文本
        
    Returns:
        包含锂盐提取结果的字典
    """
    result = identifier.extract_lithium_salt(text)
    return result.to_dict()


@tool
def extract_additives_from_text(text: str) -> dict:
    """
    从文本中提取添加剂信息
    
    识别和提取电解质中的各类添加剂，包括：
    - SEI 膜形成剂: VC, FEC, LiPO2F2
    - 导电盐: LiDFOB
    - 其他: DPPE, TMPA
    
    提取信息包括：
    - 添加剂名称和缩写
    - 添加剂类型和功能
    - 浓度信息 (wt%, %)
    
    Args:
        text: 输入文本
        
    Returns:
        包含添加剂提取结果的字典
    """
    result = identifier.extract_additives(text)
    return result.to_dict()


@tool
def identify_solid_electrolyte(text: str) -> dict:
    """
    从文本中识别固态电解质类型
    
    识别和提取固态电解质或聚合物电解质信息，包括：
    - 陶瓷电解质: NASICON, Garnet, Perovskite, LLZO
    - 聚合物电解质: PEO, PMMA, PVDF
    
    Args:
        text: 输入文本
        
    Returns:
        包含固态电解质识别结果的字典
    """
    result = identifier.extract_solid_electrolytes(text)
    return result.to_dict()
