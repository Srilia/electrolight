"""
Material Identifier - 电解质材料识别工具
用于从论文文本中自动识别和提取电解质材料体系和成分信息
"""

import re
from dataclasses import dataclass, field, asdict
from typing import Optional, List, Dict, Tuple
from enum import Enum


class ComponentType(Enum):
    """组件类型枚举"""
    SOLVENT = "solvent"
    LITHIUM_SALT = "lithium_salt"
    ADDITIVE = "additive"
    SOLID_ELECTROLYTE = "solid_electrolyte"


@dataclass
class MaterialComponent:
    """单个材料组件"""
    component_type: str  # ComponentType 的值
    name: str  # 全名
    abbreviation: Optional[str] = None  # 缩写
    concentration: Optional[float] = None  # 浓度数值
    concentration_unit: Optional[str] = None  # 浓度单位 (wt%, vol%, M, mol/L)
    confidence: float = 0.9  # 置信度 (0-1)
    source: str = "text"  # 来源
    
    def to_dict(self) -> Dict:
        return asdict(self)


@dataclass
class MaterialCompositionResult:
    """材料成分识别结果"""
    success: bool
    electrolyte_system: str = ""  # 例: "LiPF6 in EC:DMC"
    components: List[MaterialComponent] = field(default_factory=list)
    solvent_composition: Dict[str, Optional[float]] = field(default_factory=dict)  # {name: concentration}
    lithium_salt: Optional[MaterialComponent] = None
    additives: List[MaterialComponent] = field(default_factory=list)
    solid_electrolytes: List[MaterialComponent] = field(default_factory=list)
    confidence: float = 0.0
    error_message: str = ""
    
    def to_dict(self) -> Dict:
        return {
            "success": self.success,
            "electrolyte_system": self.electrolyte_system,
            "components": [c.to_dict() for c in self.components],
            "solvent_composition": self.solvent_composition,
            "lithium_salt": self.lithium_salt.to_dict() if self.lithium_salt else None,
            "additives": [a.to_dict() for a in self.additives],
            "solid_electrolytes": [s.to_dict() for s in self.solid_electrolytes],
            "confidence": self.confidence,
            "error_message": self.error_message
        }


# ============================================================================
# 材料数据库定义
# ============================================================================

SOLVENTS_DB = {
    "ec": {"full_name": "Ethylene Carbonate", "type": "cyclic_carbonate", "aliases": ["ethylene carbonate"]},
    "dmc": {"full_name": "Dimethyl Carbonate", "type": "linear_carbonate", "aliases": ["dimethyl carbonate"]},
    "emc": {"full_name": "Ethyl Methyl Carbonate", "type": "linear_carbonate", "aliases": ["ethyl methyl carbonate"]},
    "dec": {"full_name": "Diethyl Carbonate", "type": "linear_carbonate", "aliases": ["diethyl carbonate"]},
    "pc": {"full_name": "Propylene Carbonate", "type": "cyclic_carbonate", "aliases": ["propylene carbonate"]},
    "thf": {"full_name": "Tetrahydrofuran", "type": "ether", "aliases": ["tetrahydrofuran"]},
    "dmso": {"full_name": "Dimethyl Sulfoxide", "type": "polar_aprotic", "aliases": ["dimethyl sulfoxide"]},
    "dme": {"full_name": "1,2-Dimethoxyethane", "type": "ether", "aliases": ["dimethoxyethane", "glyme"]},
    "peg": {"full_name": "Polyethylene Glycol", "type": "polyether", "aliases": ["polyethylene glycol"]},
    "ppg": {"full_name": "Polypropylene Glycol", "type": "polyether", "aliases": ["polypropylene glycol"]},
    "an": {"full_name": "Acetonitrile", "type": "polar_aprotic", "aliases": ["acetonitrile"]},
}

LITHIUM_SALTS_DB = {
    "lipf6": {"full_name": "Lithium Hexafluorophosphate", "type": "inorganic", "aliases": ["lithium hexafluorophosphate"]},
    "libf4": {"full_name": "Lithium Tetrafluoroborate", "type": "inorganic", "aliases": ["lithium tetrafluoroborate"]},
    "liclo4": {"full_name": "Lithium Perchlorate", "type": "inorganic", "aliases": ["lithium perchlorate", "perchlorate"]},
    "litfsi": {"full_name": "Lithium bis(trifluoromethanesulfonyl)imide", "type": "organic", "aliases": ["lithium tfsi", "tfsi"]},
    "lifsi": {"full_name": "Lithium fluorosulfonyl", "type": "organic", "aliases": ["lithium fsi", "fsi"]},
    "libob": {"full_name": "Lithium bis(oxalato)borate", "type": "organic", "aliases": ["lithium bob"]},
}

ADDITIVES_DB = {
    "vc": {"full_name": "Vinyl Carbonate", "type": "sei_former", "aliases": ["vinyl carbonate"]},
    "fec": {"full_name": "Fluoroethylene Carbonate", "type": "sei_former", "aliases": ["fluoroethylene carbonate"]},
    "lidfob": {"full_name": "Lithium Difluoro(oxalato)borate", "type": "sei_former", "aliases": ["lithium difluoro"]},
    "lipo2f2": {"full_name": "Lithium Difluorophosphate", "type": "sei_former", "aliases": ["lithium difluorophosphate"]},
    "dppe": {"full_name": "Diphenyl Phosphite", "type": "additive", "aliases": ["diphenyl phosphite"]},
    "tmpa": {"full_name": "Trimethyl Phosphate", "type": "additive", "aliases": ["trimethyl phosphate"]},
}

SOLID_ELECTROLYTES_DB = {
    "llzo": {"full_name": "Li7La3Zr2O12", "type": "garnet", "aliases": ["li7la3zr2o12", "cubic llzo"]},
    "nasicon": {"full_name": "NASICON-type", "type": "nasicon", "aliases": ["nasicon"]},
    "garnet": {"full_name": "Garnet-type", "type": "garnet", "aliases": ["garnet ceramic"]},
    "perovskite": {"full_name": "Perovskite-type", "type": "perovskite", "aliases": ["perovskite"]},
    "peo": {"full_name": "Polyethylene Oxide", "type": "polymer", "aliases": ["polyethylene oxide", "poly(ethylene oxide)"]},
    "pmma": {"full_name": "Polymethyl Methacrylate", "type": "polymer", "aliases": ["polymethyl methacrylate"]},
    "pvdf": {"full_name": "Polyvinylidene Fluoride", "type": "polymer", "aliases": ["polyvinylidene fluoride"]},
}


# ============================================================================
# 溶剂识别器
# ============================================================================

class SolventSystemExtractor:
    """溶剂体系识别器"""
    
    def __init__(self):
        self.solvents_db = SOLVENTS_DB
    
    def extract(self, text: str) -> Tuple[List[MaterialComponent], Dict[str, Optional[float]]]:
        """
        从文本中提取溶剂信息
        
        Args:
            text: 输入文本
            
        Returns:
            (提取的溶剂组件列表, 溶剂组成字典)
        """
        solvents = []
        solvent_composition = {}
        
        text_lower = text.lower()
        
        for abbrev, info in self.solvents_db.items():
            full_name = info["full_name"]
            
            # 尝试匹配缩写和全名
            patterns = [
                rf'\b{abbrev}\b',
                rf'{re.escape(full_name)}',
            ]
            
            for pattern in patterns:
                matches = re.finditer(pattern, text_lower, re.IGNORECASE)
                for match in matches:
                    # 提取浓度信息
                    concentration, unit = self._extract_concentration(text, match.end())
                    
                    component = MaterialComponent(
                        component_type=ComponentType.SOLVENT.value,
                        name=full_name,
                        abbreviation=abbrev.upper(),
                        concentration=concentration,
                        concentration_unit=unit,
                        confidence=0.95 if abbrev in text_lower else 0.85
                    )
                    
                    solvents.append(component)
                    if full_name not in solvent_composition:
                        solvent_composition[full_name] = concentration
                    break
        
        return solvents, solvent_composition
    
    def _extract_concentration(self, text: str, start_pos: int) -> Tuple[Optional[float], Optional[str]]:
        """提取浓度信息"""
        context = text[max(0, start_pos-50):start_pos+50]
        
        # 尝试匹配浓度模式
        patterns = [
            r'(\d+(?:\.\d+)?)\s*(?:wt%|weight%)',
            r'(\d+(?:\.\d+)?)\s*(?:vol%|v/v)',
            r'(\d+(?:\.\d+)?)\s*(?:M|mol/L)',
        ]
        
        for pattern in patterns:
            match = re.search(pattern, context, re.IGNORECASE)
            if match:
                conc = float(match.group(1))
                unit = re.search(r'(wt%|weight%|vol%|v/v|M|mol/L)', match.group(0), re.IGNORECASE).group(0)
                return conc, unit
        
        return None, None


# ============================================================================
# 锂盐识别器
# ============================================================================

class LithiumSaltExtractor:
    """锂盐识别器"""
    
    def __init__(self):
        self.salts_db = LITHIUM_SALTS_DB
    
    def extract(self, text: str) -> Optional[MaterialComponent]:
        """
        从文本中提取锂盐信息
        
        Args:
            text: 输入文本
            
        Returns:
            提取的锂盐组件或 None
        """
        text_lower = text.lower()
        best_match = None
        best_confidence = 0
        
        for abbrev, info in self.salts_db.items():
            full_name = info["full_name"]
            
            # 尝试匹配缩写
            if abbrev in text_lower:
                match = re.search(rf'\b{abbrev}\b', text_lower)
                if match:
                    confidence = 0.95
                    concentration, unit = self._extract_salt_concentration(text, match.end())
                    
                    component = MaterialComponent(
                        component_type=ComponentType.LITHIUM_SALT.value,
                        name=full_name,
                        abbreviation=abbrev.upper(),
                        concentration=concentration,
                        concentration_unit=unit,
                        confidence=confidence
                    )
                    
                    if confidence > best_confidence:
                        best_match = component
                        best_confidence = confidence
        
        return best_match
    
    def _extract_salt_concentration(self, text: str, start_pos: int) -> Tuple[Optional[float], Optional[str]]:
        """提取盐的浓度信息 (通常是 M or mol/L)"""
        context = text[max(0, start_pos-100):start_pos+100]
        
        patterns = [
            r'(\d+(?:\.\d+)?)\s*(?:M|mol/L)',
            r'(\d+(?:\.\d+)?)\s*(?:mol/L)',
        ]
        
        for pattern in patterns:
            match = re.search(pattern, context, re.IGNORECASE)
            if match:
                conc = float(match.group(1))
                unit = re.search(r'(M|mol/L)', match.group(0), re.IGNORECASE).group(0)
                return conc, unit
        
        return None, None


# ============================================================================
# 添加剂识别器
# ============================================================================

class AdditiveExtractor:
    """添加剂识别器"""
    
    def __init__(self):
        self.additives_db = ADDITIVES_DB
    
    def extract(self, text: str) -> List[MaterialComponent]:
        """
        从文本中提取添加剂信息
        
        Args:
            text: 输入文本
            
        Returns:
            提取的添加剂组件列表
        """
        additives = []
        text_lower = text.lower()
        
        for abbrev, info in self.additives_db.items():
            full_name = info["full_name"]
            
            if abbrev in text_lower or full_name.lower() in text_lower:
                match = re.search(rf'\b{abbrev}\b', text_lower)
                if match:
                    concentration, unit = self._extract_additive_concentration(text, match.end())
                    
                    component = MaterialComponent(
                        component_type=ComponentType.ADDITIVE.value,
                        name=full_name,
                        abbreviation=abbrev.upper(),
                        concentration=concentration,
                        concentration_unit=unit,
                        confidence=0.9
                    )
                    
                    additives.append(component)
        
        return additives
    
    def _extract_additive_concentration(self, text: str, start_pos: int) -> Tuple[Optional[float], Optional[str]]:
        """提取添加剂浓度"""
        context = text[max(0, start_pos-50):start_pos+100]
        
        patterns = [
            r'(\d+(?:\.\d+)?)\s*(?:wt%|weight%)',
            r'(\d+(?:\.\d+)?)\s*(?:vol%)',
            r'(\d+(?:\.\d+)?)\s*(?:%)',
        ]
        
        for pattern in patterns:
            match = re.search(pattern, context, re.IGNORECASE)
            if match:
                conc = float(match.group(1))
                unit = "wt%" if "wt%" in match.group(0).lower() else "vol%" if "vol%" in match.group(0).lower() else "%"
                return conc, unit
        
        return None, None


# ============================================================================
# 固态电解质识别器
# ============================================================================

class SolidElectrolyteExtractor:
    """固态电解质识别器"""
    
    def __init__(self):
        self.solids_db = SOLID_ELECTROLYTES_DB
    
    def extract(self, text: str) -> List[MaterialComponent]:
        """
        从文本中提取固态电解质信息
        
        Args:
            text: 输入文本
            
        Returns:
            提取的固态电解质组件列表
        """
        solids = []
        text_lower = text.lower()
        
        for abbrev, info in self.solids_db.items():
            full_name = info["full_name"]
            
            patterns = [
                rf'\b{abbrev}\b',
                rf'{re.escape(full_name)}',
            ]
            
            for pattern in patterns:
                if re.search(pattern, text_lower, re.IGNORECASE):
                    component = MaterialComponent(
                        component_type=ComponentType.SOLID_ELECTROLYTE.value,
                        name=full_name,
                        abbreviation=abbrev.upper(),
                        concentration=None,
                        concentration_unit=None,
                        confidence=0.9
                    )
                    
                    solids.append(component)
                    break
        
        return solids


# ============================================================================
# 主材料识别器
# ============================================================================

class MaterialIdentifier:
    """
    材料识别器主类
    整合所有组件提取器，提供统一的识别接口
    """
    
    def __init__(self, debug: bool = False):
        self.debug = debug
        self.solvent_extractor = SolventSystemExtractor()
        self.salt_extractor = LithiumSaltExtractor()
        self.additive_extractor = AdditiveExtractor()
        self.solid_extractor = SolidElectrolyteExtractor()
    
    def identify_materials(self, text: str, context: Optional[str] = None) -> MaterialCompositionResult:
        """
        识别文本中的材料成分
        
        Args:
            text: 输入文本
            context: 上下文信息 (可选)
            
        Returns:
            MaterialCompositionResult 结果对象
        """
        try:
            result = MaterialCompositionResult(success=False)
            
            # 提取各类组件
            solvents, solvent_comp = self.solvent_extractor.extract(text)
            lithium_salt = self.salt_extractor.extract(text)
            additives = self.additive_extractor.extract(text)
            solids = self.solid_extractor.extract(text)
            
            # 汇总所有组件
            all_components = solvents + ([lithium_salt] if lithium_salt else []) + additives + solids
            
            # 生成电解质体系描述
            electrolyte_system = self._generate_system_description(
                solvents, lithium_salt, additives, solids
            )
            
            # 计算总体置信度
            if all_components:
                avg_confidence = sum(c.confidence for c in all_components) / len(all_components)
            else:
                avg_confidence = 0.0
            
            result.success = len(all_components) > 0
            result.components = all_components
            result.electrolyte_system = electrolyte_system
            result.solvent_composition = solvent_comp
            result.lithium_salt = lithium_salt
            result.additives = additives
            result.solid_electrolytes = solids
            result.confidence = avg_confidence
            
            return result
            
        except Exception as e:
            result = MaterialCompositionResult(
                success=False,
                error_message=str(e)
            )
            if self.debug:
                raise
            return result
    
    def _generate_system_description(
        self,
        solvents: List[MaterialComponent],
        salt: Optional[MaterialComponent],
        additives: List[MaterialComponent],
        solids: List[MaterialComponent]
    ) -> str:
        """生成电解质体系描述"""
        parts = []
        
        # 盐
        if salt:
            parts.append(salt.abbreviation or salt.name)
        
        # 溶剂
        if solvents:
            solvent_str = ":".join([s.abbreviation or s.name for s in solvents])
            parts.append(f"in {solvent_str}")
        
        # 添加剂
        if additives:
            additive_str = ", ".join([a.abbreviation or a.name for a in additives])
            parts.append(f"with {additive_str}")
        
        # 固态电解质
        if solids:
            solid_str = ", ".join([s.abbreviation or s.name for s in solids])
            parts.append(f"(solid: {solid_str})")
        
        return " ".join(parts)
    
    def extract_solvents(self, text: str) -> MaterialCompositionResult:
        """提取溶剂信息"""
        solvents, comp = self.solvent_extractor.extract(text)
        return MaterialCompositionResult(
            success=len(solvents) > 0,
            components=solvents,
            solvent_composition=comp,
            confidence=sum(s.confidence for s in solvents) / len(solvents) if solvents else 0
        )
    
    def extract_lithium_salt(self, text: str) -> MaterialCompositionResult:
        """提取锂盐信息"""
        salt = self.salt_extractor.extract(text)
        return MaterialCompositionResult(
            success=salt is not None,
            components=[salt] if salt else [],
            lithium_salt=salt,
            confidence=salt.confidence if salt else 0
        )
    
    def extract_additives(self, text: str) -> MaterialCompositionResult:
        """提取添加剂信息"""
        additives = self.additive_extractor.extract(text)
        return MaterialCompositionResult(
            success=len(additives) > 0,
            components=additives,
            additives=additives,
            confidence=sum(a.confidence for a in additives) / len(additives) if additives else 0
        )
    
    def extract_solid_electrolytes(self, text: str) -> MaterialCompositionResult:
        """提取固态电解质信息"""
        solids = self.solid_extractor.extract(text)
        return MaterialCompositionResult(
            success=len(solids) > 0,
            components=solids,
            solid_electrolytes=solids,
            confidence=sum(s.confidence for s in solids) / len(solids) if solids else 0
        )
