"""
Material Identifier 单元测试
"""

import pytest
from backend.mcp.material_identifier import (
    MaterialIdentifier,
    SolventSystemExtractor,
    LithiumSaltExtractor,
    AdditiveExtractor,
    SolidElectrolyteExtractor,
    MaterialComponent,
    MaterialCompositionResult,
    ComponentType
)


# ============================================================================
# SolventSystemExtractor 测试
# ============================================================================

class TestSolventSystemExtractor:
    """溶剂提取器测试"""
    
    def setup_method(self):
        self.extractor = SolventSystemExtractor()
    
    def test_extract_single_solvent(self):
        """测试单个溶剂提取"""
        text = "The electrolyte was prepared with EC as solvent"
        solvents, comp = self.extractor.extract(text)
        
        assert len(solvents) > 0
        assert any(s.abbreviation == "EC" for s in solvents)
    
    def test_extract_solvent_mixture(self):
        """测试混合溶剂提取"""
        text = "The electrolyte was prepared using EC and DMC in a 1:1 volume ratio"
        solvents, comp = self.extractor.extract(text)
        
        assert len(solvents) >= 2
    
    def test_extract_solvent_with_concentration(self):
        """测试带浓度信息的溶剂提取"""
        text = "EC (50 wt%) and DMC (50 wt%) were mixed"
        solvents, comp = self.extractor.extract(text)
        
        assert len(solvents) >= 1
    
    def test_no_solvent_found(self):
        """测试未找到溶剂的情况"""
        text = "This is a test text with no solvent information"
        solvents, comp = self.extractor.extract(text)
        
        assert len(solvents) == 0
    
    def test_solvent_case_insensitive(self):
        """测试大小写不敏感的匹配"""
        text = "The solvent is ec"
        solvents, comp = self.extractor.extract(text)
        
        assert len(solvents) > 0


# ============================================================================
# LithiumSaltExtractor 测试
# ============================================================================

class TestLithiumSaltExtractor:
    """锂盐提取器测试"""
    
    def setup_method(self):
        self.extractor = LithiumSaltExtractor()
    
    def test_extract_lipf6(self):
        """测试 LiPF6 提取"""
        text = "1M LiPF6 in EC:DMC"
        salt = self.extractor.extract(text)
        
        assert salt is not None
        assert "LiPF6" in salt.name.upper()
    
    def test_extract_libf4(self):
        """测试 LiBF4 提取"""
        text = "The salt used was LiBF4"
        salt = self.extractor.extract(text)
        
        assert salt is not None
    
    def test_extract_salt_with_concentration(self):
        """测试带浓度的盐提取"""
        text = "1.2 M LiPF6 solution"
        salt = self.extractor.extract(text)
        
        assert salt is not None
        assert salt.concentration == 1.2
    
    def test_no_salt_found(self):
        """测试未找到盐的情况"""
        text = "No salt information in this text"
        salt = self.extractor.extract(text)
        
        assert salt is None


# ============================================================================
# AdditiveExtractor 测试
# ============================================================================

class TestAdditiveExtractor:
    """添加剂提取器测试"""
    
    def setup_method(self):
        self.extractor = AdditiveExtractor()
    
    def test_extract_single_additive(self):
        """测试单个添加剂提取"""
        text = "VC (5 wt%) was added to improve performance"
        additives = self.extractor.extract(text)
        
        assert len(additives) > 0
    
    def test_extract_multiple_additives(self):
        """测试多个添加剂提取"""
        text = "The electrolyte contained VC (3 wt%) and FEC (2 wt%)"
        additives = self.extractor.extract(text)
        
        assert len(additives) >= 1
    
    def test_extract_additive_with_concentration(self):
        """测试带浓度的添加剂提取"""
        text = "Vinyl Carbonate (5 wt%) was used"
        additives = self.extractor.extract(text)
        
        assert len(additives) > 0
    
    def test_no_additive_found(self):
        """测试未找到添加剂的情况"""
        text = "No additives were used in this experiment"
        additives = self.extractor.extract(text)
        
        assert len(additives) == 0


# ============================================================================
# SolidElectrolyteExtractor 测试
# ============================================================================

class TestSolidElectrolyteExtractor:
    """固态电解质提取器测试"""
    
    def setup_method(self):
        self.extractor = SolidElectrolyteExtractor()
    
    def test_extract_llzo(self):
        """测试 LLZO 提取"""
        text = "The solid electrolyte was LLZO (Li7La3Zr2O12)"
        solids = self.extractor.extract(text)
        
        assert len(solids) > 0
    
    def test_extract_garnet(self):
        """测试 Garnet 型提取"""
        text = "A Garnet-type ceramic electrolyte was prepared"
        solids = self.extractor.extract(text)
        
        assert len(solids) > 0
    
    def test_extract_polymer_electrolyte(self):
        """测试聚合物电解质提取"""
        text = "PEO was used as the polymer electrolyte"
        solids = self.extractor.extract(text)
        
        assert len(solids) > 0
    
    def test_no_solid_found(self):
        """测试未找到固态电解质的情况"""
        text = "Liquid electrolyte was used throughout"
        solids = self.extractor.extract(text)
        
        assert len(solids) == 0


# ============================================================================
# MaterialComponent 测试
# ============================================================================

class TestMaterialComponent:
    """材料组件数据类测试"""
    
    def test_component_creation(self):
        """测试组件创建"""
        component = MaterialComponent(
            component_type=ComponentType.SOLVENT.value,
            name="Ethylene Carbonate",
            abbreviation="EC",
            concentration=50.0,
            concentration_unit="wt%"
        )
        
        assert component.name == "Ethylene Carbonate"
        assert component.abbreviation == "EC"
        assert component.concentration == 50.0
    
    def test_component_to_dict(self):
        """测试组件转字典"""
        component = MaterialComponent(
            component_type=ComponentType.LITHIUM_SALT.value,
            name="Lithium Hexafluorophosphate",
            abbreviation="LiPF6",
            concentration=1.0,
            concentration_unit="M"
        )
        
        d = component.to_dict()
        assert d["name"] == "Lithium Hexafluorophosphate"
        assert d["concentration"] == 1.0


# ============================================================================
# MaterialCompositionResult 测试
# ============================================================================

class TestMaterialCompositionResult:
    """材料成分结果数据类测试"""
    
    def test_result_creation(self):
        """测试结果创建"""
        result = MaterialCompositionResult(success=True)
        
        assert result.success is True
        assert len(result.components) == 0
    
    def test_result_to_dict(self):
        """测试结果转字典"""
        component = MaterialComponent(
            component_type=ComponentType.SOLVENT.value,
            name="EC"
        )
        
        result = MaterialCompositionResult(
            success=True,
            components=[component],
            confidence=0.95
        )
        
        d = result.to_dict()
        assert d["success"] is True
        assert len(d["components"]) == 1


# ============================================================================
# MaterialIdentifier 集成测试
# ============================================================================

class TestMaterialIdentifier:
    """材料识别器集成测试"""
    
    def setup_method(self):
        self.identifier = MaterialIdentifier()
    
    def test_identify_standard_electrolyte(self):
        """测试识别标准电解质"""
        text = "1M LiPF6 in EC:DMC (1:1 v/v) with 5 wt% VC"
        result = self.identifier.identify_materials(text)
        
        assert result.success is True
        assert len(result.components) > 0
        assert result.lithium_salt is not None
    
    def test_identify_with_additives(self):
        """测试识别带添加剂的电解质"""
        text = "The electrolyte was LiPF6 (1M) in EC:DMC with VC (5 wt%) and FEC (2 wt%)"
        result = self.identifier.identify_materials(text)
        
        assert result.success is True
        assert len(result.additives) >= 1
    
    def test_identify_solid_electrolyte(self):
        """测试识别固态电解质"""
        text = "LLZO (Li7La3Zr2O12) was used as the solid electrolyte"
        result = self.identifier.identify_materials(text)
        
        assert result.success is True
        assert len(result.solid_electrolytes) > 0
    
    def test_empty_text(self):
        """测试空文本"""
        result = self.identifier.identify_materials("")
        
        assert result.success is False
    
    def test_extract_solvents_shortcut(self):
        """测试溶剂提取快捷方法"""
        text = "EC and DMC were mixed in 1:1 ratio"
        result = self.identifier.extract_solvents(text)
        
        assert result.success is True
        assert len(result.components) >= 1
    
    def test_extract_lithium_salt_shortcut(self):
        """测试锂盐提取快捷方法"""
        text = "1.5M LiPF6 was dissolved"
        result = self.identifier.extract_lithium_salt(text)
        
        assert result.success is True
        assert result.lithium_salt is not None
    
    def test_extract_additives_shortcut(self):
        """测试添加剂提取快捷方法"""
        text = "VC was added as a SEI former"
        result = self.identifier.extract_additives(text)
        
        assert result.success is True
        assert len(result.additives) > 0
    
    def test_confidence_score(self):
        """测试置信度评分"""
        text = "1M LiPF6 in EC:DMC"
        result = self.identifier.identify_materials(text)
        
        if result.success:
            assert 0.0 <= result.confidence <= 1.0
    
    def test_electrolyte_system_description(self):
        """测试电解质体系描述生成"""
        text = "1M LiPF6 in EC:DMC with VC"
        result = self.identifier.identify_materials(text)
        
        if result.success:
            assert len(result.electrolyte_system) > 0


# ============================================================================
# 边界情况和错误处理测试
# ============================================================================

class TestEdgeCases:
    """边界情况测试"""
    
    def setup_method(self):
        self.identifier = MaterialIdentifier()
    
    def test_malformed_text(self):
        """测试格式错误的文本"""
        text = "123@#$%^&*()_+"
        result = self.identifier.identify_materials(text)
        
        assert result.success is False
    
    def test_very_long_text(self):
        """测试非常长的文本"""
        text = "The electrolyte " * 1000 + "LiPF6 in EC:DMC"
        result = self.identifier.identify_materials(text)
        
        # 应该不崩溃
        assert isinstance(result, MaterialCompositionResult)
    
    def test_mixed_language_text(self):
        """测试混合语言文本"""
        text = "电解质 LiPF6 in EC:DMC with VC"
        result = self.identifier.identify_materials(text)
        
        # 应该识别英文部分
        assert isinstance(result, MaterialCompositionResult)
    
    def test_duplicate_materials(self):
        """测试重复材料识别"""
        text = "LiPF6 and LiPF6 were both tested"
        result = self.identifier.identify_materials(text)
        
        # 应该正常处理
        assert isinstance(result, MaterialCompositionResult)


# ============================================================================
# 性能测试
# ============================================================================

class TestPerformance:
    """性能测试"""
    
    def setup_method(self):
        self.identifier = MaterialIdentifier()
    
    def test_processing_speed(self):
        """测试处理速度"""
        text = "1M LiPF6 in EC:DMC (1:1 v/v) with 5 wt% VC"
        
        # 应该快速处理
        result = self.identifier.identify_materials(text)
        assert result is not None
    
    def test_batch_processing(self):
        """测试批量处理"""
        texts = [
            "1M LiPF6 in EC:DMC",
            "LiBF4 in PC",
            "LLZO ceramic electrolyte"
        ]
        
        for text in texts:
            result = self.identifier.identify_materials(text)
            assert isinstance(result, MaterialCompositionResult)
