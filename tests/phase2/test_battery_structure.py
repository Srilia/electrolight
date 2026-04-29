"""
Unit tests for Battery Structure Parser

Comprehensive test suite with 40+ tests covering all extractors,
data classes, and the main orchestrator.
"""

import pytest
from backend.mcp.battery_structure import (
    BatteryStructureParser,
    CellConfigExtractor,
    TestConditionExtractor,
    ElectrodeExtractor,
    SeparatorExtractor,
    ParameterExtractor,
    BatteryCell,
    ElectrodeMaterial,
    Separator,
    TestCondition,
    BatteryStructureResult,
    CellType,
)


# ============================================================================
# FIXTURES
# ============================================================================

@pytest.fixture
def cell_config_extractor():
    """Create CellConfigExtractor instance"""
    return CellConfigExtractor()


@pytest.fixture
def test_condition_extractor():
    """Create TestConditionExtractor instance"""
    return TestConditionExtractor()


@pytest.fixture
def electrode_extractor():
    """Create ElectrodeExtractor instance"""
    return ElectrodeExtractor()


@pytest.fixture
def separator_extractor():
    """Create SeparatorExtractor instance"""
    return SeparatorExtractor()


@pytest.fixture
def parameter_extractor():
    """Create ParameterExtractor instance"""
    return ParameterExtractor()


@pytest.fixture
def battery_parser():
    """Create BatteryStructureParser instance"""
    return BatteryStructureParser()


# ============================================================================
# TEST CELL CONFIG EXTRACTOR
# ============================================================================

class TestCellConfigExtractor:
    """Test battery cell configuration extraction"""

    def test_identify_half_cell(self, cell_config_extractor):
        """Test identification of half-cell"""
        text = "The half-cell consisted of lithium metal as the anode and LiCoO2 as the cathode"
        cell, conf = cell_config_extractor.extract(text)
        assert cell.cell_type == 'HALF_CELL'
        assert conf > 0.5

    def test_identify_full_cell(self, cell_config_extractor):
        """Test identification of full-cell"""
        text = "A full cell was assembled with graphite anode, separator, and LiCoO2 cathode"
        cell, conf = cell_config_extractor.extract(text)
        assert cell.cell_type == 'FULL_CELL'
        assert conf > 0.5

    def test_identify_symmetric_cell(self, cell_config_extractor):
        """Test identification of symmetric cell"""
        text = "The symmetric cell used LiCoO2 as both electrodes"
        cell, conf = cell_config_extractor.extract(text)
        assert cell.cell_type == 'SYMMETRIC'

    def test_identify_pouch_cell(self, cell_config_extractor):
        """Test identification of pouch cell"""
        text = "A pouch cell was fabricated with the following configuration"
        cell, conf = cell_config_extractor.extract(text)
        assert cell.cell_type == 'POUCH_CELL'

    def test_extract_licocoo2_cathode(self, cell_config_extractor):
        """Test LiCoO2 cathode recognition"""
        text = "LiCoO2 was used as the cathode material"
        cell, _ = cell_config_extractor.extract(text)
        assert cell.cathode == 'LiCoO2'

    def test_extract_nmc_cathode(self, cell_config_extractor):
        """Test NMC cathode recognition"""
        text = "NMC532 cathode material was employed"
        cell, _ = cell_config_extractor.extract(text)
        assert cell.cathode == 'NMC'

    def test_extract_lfp_cathode(self, cell_config_extractor):
        """Test LFP cathode recognition"""
        text = "LiFePO4 was used as the positive electrode"
        cell, _ = cell_config_extractor.extract(text)
        assert cell.cathode == 'LFP'

    def test_extract_graphite_anode(self, cell_config_extractor):
        """Test graphite anode recognition"""
        text = "Graphite anode with natural carbon"
        cell, _ = cell_config_extractor.extract(text)
        assert cell.anode == 'Graphite'

    def test_extract_si_anode(self, cell_config_extractor):
        """Test silicon anode recognition"""
        text = "Silicon-based anode material"
        cell, _ = cell_config_extractor.extract(text)
        assert cell.anode == 'Si'

    def test_extract_li_metal_anode(self, cell_config_extractor):
        """Test lithium metal anode recognition"""
        text = "Lithium metal was used as the negative electrode"
        cell, _ = cell_config_extractor.extract(text)
        assert cell.anode == 'Li-metal'

    def test_extract_separator(self, cell_config_extractor):
        """Test separator recognition"""
        text = "Celgard 2320 separator was used between the electrodes"
        cell, _ = cell_config_extractor.extract(text)
        assert cell.separator == 'Celgard 2320'

    def test_confidence_calculation(self, cell_config_extractor):
        """Test confidence score calculation"""
        text = "Half-cell with graphite anode and LiCoO2 cathode with Celgard 2320 separator"
        cell, conf = cell_config_extractor.extract(text)
        assert 0.5 < conf <= 1.0

    def test_unknown_cell_type(self, cell_config_extractor):
        """Test handling of unknown cell type"""
        text = "Some random battery text without clear configuration"
        cell, _ = cell_config_extractor.extract(text)
        assert cell.cell_type in ['UNKNOWN', 'HALF_CELL', 'FULL_CELL']


# ============================================================================
# TEST TEST CONDITION EXTRACTOR
# ============================================================================

class TestTestConditionExtractor:
    """Test extraction of test conditions"""

    def test_extract_temperature_single(self, test_condition_extractor):
        """Test extraction of single temperature"""
        text = "Testing was performed at 25°C"
        conditions, _ = test_condition_extractor.extract(text)
        assert len(conditions) > 0
        assert any('25' in str(c.temperature) if c.temperature else False for c in conditions)

    def test_extract_temperature_range(self, test_condition_extractor):
        """Test extraction of temperature range"""
        text = "Temperature range of -20 ~ 60°C was tested"
        conditions, _ = test_condition_extractor.extract(text)
        assert len(conditions) > 0

    def test_extract_voltage_window(self, test_condition_extractor):
        """Test extraction of voltage window"""
        text = "Voltage window of 2.5-4.3V vs Li/Li⁺"
        conditions, _ = test_condition_extractor.extract(text)
        assert len(conditions) > 0
        assert any('2.5' in str(c.voltage_window) if c.voltage_window else False for c in conditions)

    def test_extract_cycle_rate_c_value(self, test_condition_extractor):
        """Test extraction of C-rate"""
        text = "Cell was cycled at 0.5C"
        conditions, _ = test_condition_extractor.extract(text)
        assert len(conditions) > 0
        assert any('0.5' in str(c.cycle_rate) if c.cycle_rate else False for c in conditions)

    def test_extract_protocol_gitt(self, test_condition_extractor):
        """Test extraction of GITT protocol"""
        text = "GITT measurements were performed on the cell"
        conditions, _ = test_condition_extractor.extract(text)
        assert len(conditions) > 0
        assert any(c.protocol and 'GITT' in c.protocol for c in conditions)

    def test_extract_protocol_eis(self, test_condition_extractor):
        """Test extraction of EIS protocol"""
        text = "Electrochemical Impedance Spectroscopy measurements"
        conditions, _ = test_condition_extractor.extract(text)
        assert len(conditions) > 0
        assert any(c.protocol and 'EIS' in c.protocol for c in conditions)

    def test_extract_cycle_number(self, test_condition_extractor):
        """Test extraction of cycle count"""
        text = "The cell was cycled for 1000 cycles at 25°C"
        conditions, _ = test_condition_extractor.extract(text)
        assert len(conditions) > 0
        assert any(c.cycle_number == 1000 for c in conditions)

    def test_extract_multiple_conditions(self, test_condition_extractor):
        """Test extraction of multiple conditions from single text"""
        text = "Testing at 25°C with voltage window 2.5-4.3V at 0.5C for 100 cycles"
        conditions, _ = test_condition_extractor.extract(text)
        assert len(conditions) >= 1
        assert all(isinstance(c, TestCondition) for c in conditions)

    def test_room_temperature_inference(self, test_condition_extractor):
        """Test inference of room temperature"""
        text = "Measurements at room temperature"
        temps = test_condition_extractor._extract_temperature(text)
        assert any('25' in t for t in temps)

    def test_empty_text_handling(self, test_condition_extractor):
        """Test handling of empty text"""
        text = ""
        conditions, _ = test_condition_extractor.extract(text)
        assert len(conditions) >= 1
        assert all(isinstance(c, TestCondition) for c in conditions)


# ============================================================================
# TEST ELECTRODE EXTRACTOR
# ============================================================================

class TestElectrodeExtractor:
    """Test extraction of electrode materials"""

    def test_extract_composition_basic(self, electrode_extractor):
        """Test extraction of electrode composition"""
        text = "NMC 90% coated with 10% carbon"
        electrode, conf = electrode_extractor.extract(text, 'NMC', 'Graphite')
        assert electrode is not None
        assert electrode.cathode == 'NMC'

    def test_extract_cathode_thickness(self, electrode_extractor):
        """Test extraction of cathode thickness"""
        text = "The cathode thickness was 100 μm"
        electrode, _ = electrode_extractor.extract(text, 'LiCoO2', 'Graphite')
        assert electrode.cathode_thickness == 100.0

    def test_extract_anode_thickness(self, electrode_extractor):
        """Test extraction of anode thickness"""
        text = "Graphite anode with 80 μm thickness"
        electrode, _ = electrode_extractor.extract(text, 'LiCoO2', 'Graphite')
        assert electrode.anode_thickness == 80.0

    def test_extract_mass_loading_cathode(self, electrode_extractor):
        """Test extraction of cathode mass loading"""
        text = "LiCoO2 cathode with mass loading of 10 mg/cm²"
        electrode, _ = electrode_extractor.extract(text, 'LiCoO2', 'Graphite')
        assert electrode.cathode_mass_loading == 10.0

    def test_extract_mass_loading_anode(self, electrode_extractor):
        """Test extraction of anode mass loading"""
        text = "Graphite anode with 5 mg/cm² loading"
        electrode, _ = electrode_extractor.extract(text, 'LiCoO2', 'Graphite')
        assert electrode.anode_mass_loading == 5.0

    def test_extract_cathode_doping(self, electrode_extractor):
        """Test extraction of cathode doping"""
        text = "ZrO2-coated NMC cathode material"
        electrode, _ = electrode_extractor.extract(text, 'NMC', 'Graphite')
        assert electrode.cathode_doping == 'ZrO2'

    def test_extract_anode_doping(self, electrode_extractor):
        """Test extraction of anode doping"""
        text = "Al2O3 modified graphite anode"
        electrode, _ = electrode_extractor.extract(text, 'LiCoO2', 'Graphite')
        assert electrode.anode_doping == 'Al2O3'

    def test_confidence_score_with_details(self, electrode_extractor):
        """Test confidence score when details are provided"""
        text = "NMC cathode (100 μm, 10 mg/cm²) and graphite anode (80 μm, 5 mg/cm²)"
        electrode, conf = electrode_extractor.extract(text, 'NMC', 'Graphite')
        assert conf > 0.7

    def test_confidence_score_minimal(self, electrode_extractor):
        """Test confidence score with minimal information"""
        text = "Electrode materials were used"
        electrode, conf = electrode_extractor.extract(text, 'NMC', 'Graphite')
        assert 0 < conf < 0.7


# ============================================================================
# TEST SEPARATOR EXTRACTOR
# ============================================================================

class TestSeparatorExtractor:
    """Test extraction of separator materials"""

    def test_extract_celgard_separator(self, separator_extractor):
        """Test extraction of Celgard 2320 separator"""
        text = "Celgard 2320 separator was used between electrodes"
        separator, conf = separator_extractor.extract(text)
        assert separator.material == 'Celgard 2320'
        assert conf > 0.5

    def test_extract_asahi_kasei_separator(self, separator_extractor):
        """Test extraction of Asahi Kasei separator"""
        text = "An Asahi Kasei membrane was employed"
        separator, conf = separator_extractor.extract(text)
        assert 'Asahi' in separator.material or separator.material == 'Asahi Kasei'

    def test_extract_separator_material_type(self, separator_extractor):
        """Test extraction of separator material type"""
        text = "Celgard 2320 PP separator"
        separator, _ = separator_extractor.extract(text)
        assert separator.material_type == 'PP'

    def test_extract_separator_thickness(self, separator_extractor):
        """Test extraction of separator thickness"""
        text = "The separator thickness was 25 μm"
        separator, _ = separator_extractor.extract(text)
        assert separator.thickness == 25.0

    def test_extract_porosity(self, separator_extractor):
        """Test extraction of separator porosity"""
        text = "Separator with porosity of 45%"
        separator, _ = separator_extractor.extract(text)
        assert separator.porosity == 45.0

    def test_extract_multiple_properties(self, separator_extractor):
        """Test extraction of multiple separator properties"""
        text = "Celgard 2320 (PP) separator, 25 μm thickness, 50% porosity"
        separator, conf = separator_extractor.extract(text)
        assert separator.material is not None
        assert separator.thickness == 25.0
        assert separator.porosity == 50.0
        assert conf > 0.6

    def test_glass_fiber_separator(self, separator_extractor):
        """Test extraction of glass fiber separator"""
        text = "Glass fiber separator was employed"
        separator, _ = separator_extractor.extract(text)
        assert 'Glass' in separator.material


# ============================================================================
# TEST PARAMETER EXTRACTOR
# ============================================================================

class TestParameterExtractor:
    """Test extraction of numerical parameters"""

    def test_extract_mass_loadings(self, parameter_extractor):
        """Test extraction of mass loading values"""
        text = "Cathode loading: 10 mg/cm², anode loading: 5 mg/cm²"
        params = parameter_extractor.extract(text)
        assert len(params['mass_loadings']) > 0

    def test_extract_thicknesses(self, parameter_extractor):
        """Test extraction of thickness values"""
        text = "Cathode: 100 μm, Anode: 80 μm"
        params = parameter_extractor.extract(text)
        assert len(params['thicknesses']) > 0
        assert 100.0 in params['thicknesses'].values() or 80.0 in params['thicknesses'].values()

    def test_extract_current_densities(self, parameter_extractor):
        """Test extraction of current density"""
        text = "Current density of 0.5 mA cm²"
        params = parameter_extractor.extract(text)
        assert len(params['current_densities']) > 0

    def test_extract_cycle_numbers(self, parameter_extractor):
        """Test extraction of cycle count"""
        text = "Tested for 1000 cycles"
        params = parameter_extractor.extract(text)
        assert 1000 in params['cycle_numbers']

    def test_extract_all_parameters(self, parameter_extractor):
        """Test extraction of all parameter types"""
        text = "Cell: 10 mg/cm² loading, 100 μm thickness, 0.5 mA cm², 1000 cycles at 25°C"
        params = parameter_extractor.extract(text)
        assert len(params['mass_loadings']) > 0
        assert len(params['thicknesses']) > 0
        assert len(params['current_densities']) > 0
        assert len(params['cycle_numbers']) > 0
        assert len(params['temperatures']) > 0


# ============================================================================
# TEST MAIN ORCHESTRATOR
# ============================================================================

class TestBatteryStructureParser:
    """Test main BatteryStructureParser orchestrator"""

    def test_parse_simple_half_cell(self, battery_parser):
        """Test parsing a simple half-cell description"""
        text = """
        The half-cell consisted of lithium metal (500 μm) as the anode,
        LiCoO2 cathode (10 mg/cm²), and 1M LiPF6 in EC:DMC (1:1) as the electrolyte.
        Testing was performed at 25°C in voltage range 2.5-4.3V at 0.5C.
        Celgard 2320 separator was used.
        """
        result = battery_parser.parse_battery_structure(text)

        assert isinstance(result, BatteryStructureResult)
        assert result.cell_info.cell_type == 'HALF_CELL'
        assert result.cell_info.cathode == 'LiCoO2'
        assert result.cell_info.anode == 'Li-metal'
        assert result.confidence > 0.5

    def test_parse_full_cell(self, battery_parser):
        """Test parsing a full-cell description"""
        text = """
        A full cell was assembled with graphite anode, LiCoO2 cathode, and
        1M LiPF6 in EC:DMC electrolyte. Celgard 2320 separator was used.
        The cell was cycled at 0.5C between 2.5-4.3V.
        """
        result = battery_parser.parse_battery_structure(text)

        assert result.cell_info.cell_type == 'FULL_CELL'
        assert result.cell_info.cathode == 'LiCoO2'
        assert result.cell_info.anode == 'Graphite'

    def test_parse_with_test_conditions(self, battery_parser):
        """Test parsing including test conditions"""
        text = """
        Testing at room temperature with GITT measurements.
        Temperature: 25°C, Voltage: 2.5-4.3V, Rate: 1C
        """
        result = battery_parser.parse_battery_structure(text)

        assert len(result.test_conditions) > 0
        assert 'Test Conditions' in result.identified_sections

    def test_parse_with_separator_info(self, battery_parser):
        """Test parsing including separator information"""
        text = """
        Celgard 2320 (PP) separator with 25 μm thickness and 50% porosity
        """
        result = battery_parser.parse_battery_structure(text)

        assert result.separator.material is not None
        assert result.separator.thickness == 25.0
        assert result.separator.porosity == 50.0

    def test_extract_cell_configuration_only(self, battery_parser):
        """Test extracting only cell configuration"""
        text = "Half-cell with Li metal anode and LiCoO2 cathode"
        cell = battery_parser.extract_cell_configuration(text)

        assert isinstance(cell, BatteryCell)
        assert cell.cell_type == 'HALF_CELL'

    def test_extract_test_conditions_only(self, battery_parser):
        """Test extracting only test conditions"""
        text = "Testing at 25°C with 0.5C rate and 2.5-4.3V window"
        conditions = battery_parser.extract_test_conditions(text)

        assert isinstance(conditions, list)
        assert len(conditions) > 0

    def test_extract_electrode_materials_only(self, battery_parser):
        """Test extracting only electrode materials"""
        text = "LiCoO2 cathode (10 mg/cm², 100 μm) and graphite anode (5 mg/cm², 80 μm)"
        electrode = battery_parser.extract_electrode_materials(text)

        assert isinstance(electrode, ElectrodeMaterial)
        assert electrode.cathode_thickness == 100.0
        assert electrode.anode_thickness == 80.0

    def test_extract_separator_material_only(self, battery_parser):
        """Test extracting only separator material"""
        text = "Celgard 2320 separator, 25 μm thick, 50% porosity"
        separator = battery_parser.extract_separator_material(text)

        assert isinstance(separator, Separator)
        assert 'Celgard' in separator.material

    def test_extract_parameters_only(self, battery_parser):
        """Test extracting only parameters"""
        text = "Cell: 10 mg/cm² loading, 100 μm thickness, 0.5 mA cm²"
        params = battery_parser.extract_parameters(text)

        assert isinstance(params, dict)
        assert 'mass_loadings' in params
        assert 'thicknesses' in params

    def test_error_handling(self, battery_parser):
        """Test error handling in parsing"""
        text = None
        try:
            # Should handle gracefully
            result = battery_parser.parse_battery_structure(text or "")
            assert result.error_message is None or isinstance(result.error_message, str)
        except:
            pytest.fail("Parser should handle errors gracefully")

    def test_identified_sections_tracking(self, battery_parser):
        """Test tracking of identified sections"""
        text = """
        Half-cell with Li metal and LiCoO2.
        Testing at 25°C, 0.5C rate, 2.5-4.3V window.
        Celgard 2320 separator.
        """
        result = battery_parser.parse_battery_structure(text)

        assert len(result.identified_sections) > 0
        assert all(isinstance(section, str) for section in result.identified_sections)


# ============================================================================
# TEST DATA CLASSES
# ============================================================================

class TestDataClasses:
    """Test data class functionality"""

    def test_battery_cell_creation(self):
        """Test BatteryCell dataclass creation"""
        cell = BatteryCell(
            cell_type='HALF_CELL',
            anode='Li-metal',
            cathode='LiCoO2',
            confidence=0.9
        )
        assert cell.cell_type == 'HALF_CELL'
        assert cell.anode == 'Li-metal'
        assert cell.cathode == 'LiCoO2'

    def test_battery_cell_to_dict(self):
        """Test BatteryCell serialization"""
        cell = BatteryCell(
            cell_type='FULL_CELL',
            anode='Graphite',
            cathode='NMC',
        )
        cell_dict = cell.to_dict()
        assert isinstance(cell_dict, dict)
        assert cell_dict['cell_type'] == 'FULL_CELL'

    def test_electrode_material_creation(self):
        """Test ElectrodeMaterial dataclass creation"""
        electrode = ElectrodeMaterial(
            cathode='LiCoO2',
            anode='Graphite',
            cathode_thickness=100.0,
            anode_thickness=80.0,
        )
        assert electrode.cathode_thickness == 100.0
        assert electrode.anode_thickness == 80.0

    def test_separator_creation(self):
        """Test Separator dataclass creation"""
        separator = Separator(
            material='Celgard 2320',
            material_type='PP',
            thickness=25.0,
            porosity=50.0,
        )
        assert separator.thickness == 25.0
        assert separator.porosity == 50.0

    def test_test_condition_creation(self):
        """Test TestCondition dataclass creation"""
        tc = TestCondition(
            temperature='25°C',
            voltage_window='2.5-4.3V',
            cycle_rate='0.5C',
            protocol='CC-CV',
        )
        assert tc.temperature == '25°C'
        assert tc.voltage_window == '2.5-4.3V'

    def test_battery_structure_result_to_dict(self):
        """Test BatteryStructureResult serialization"""
        result = BatteryStructureResult(
            cell_info=BatteryCell(
                cell_type='HALF_CELL',
                anode='Li-metal',
                cathode='LiCoO2',
            ),
            electrodes=ElectrodeMaterial(
                cathode='LiCoO2',
                anode='Li-metal',
            ),
            separator=Separator(
                material='Celgard 2320',
            ),
            confidence=0.9,
        )
        result_dict = result.to_dict()
        assert isinstance(result_dict, dict)
        assert 'cell_info' in result_dict
        assert 'electrodes' in result_dict
        assert 'separator' in result_dict


# ============================================================================
# TEST EDGE CASES
# ============================================================================

class TestEdgeCases:
    """Test edge cases and unusual inputs"""

    def test_empty_text_input(self, battery_parser):
        """Test handling of empty text"""
        result = battery_parser.parse_battery_structure("")
        assert isinstance(result, BatteryStructureResult)
        assert result.confidence >= 0.0

    def test_very_long_text(self, battery_parser):
        """Test handling of very long text"""
        text = "Half-cell. " * 1000
        result = battery_parser.parse_battery_structure(text)
        assert isinstance(result, BatteryStructureResult)

    def test_special_characters_and_unicode(self, battery_parser):
        """Test handling of special characters"""
        text = "Cell with μm, °C, Ω, mAh/g symbols"
        result = battery_parser.parse_battery_structure(text)
        assert isinstance(result, BatteryStructureResult)

    def test_conflicting_information(self, battery_parser):
        """Test handling of conflicting cell types mentioned"""
        text = "Half-cell but also full-cell with graphite and LiCoO2"
        result = battery_parser.parse_battery_structure(text)
        assert isinstance(result, BatteryStructureResult)

    def test_materials_not_in_database(self, battery_parser):
        """Test handling of unknown materials"""
        text = "Cell with CustomMaterial A and PropietaryCompound B"
        result = battery_parser.parse_battery_structure(text)
        # Should still return a result, even with unknown materials
        assert isinstance(result, BatteryStructureResult)

    def test_malformed_numbers(self, cell_config_extractor):
        """Test handling of malformed numbers"""
        text = "Thickness ... 25 ... 30 μm"
        cell, conf = cell_config_extractor.extract(text)
        assert isinstance(cell, BatteryCell)

    def test_multiple_similar_materials(self, battery_parser):
        """Test handling when multiple NMC variants are mentioned"""
        text = "NMC, NMC811, NMC622, and other variations were tested"
        result = battery_parser.parse_battery_structure(text)
        # Should pick one (likely the first found)
        assert result.cell_info.cathode in ['NMC', 'Unknown']


# ============================================================================
# TEST INTEGRATION
# ============================================================================

class TestIntegration:
    """Integration tests with realistic scenarios"""

    def test_comprehensive_battery_description(self, battery_parser):
        """Test comprehensive battery structure description"""
        text = """
        The electrochemical cell was a half-cell assembled in an argon-filled 
        glovebox at 25°C. The cell consisted of:
        
        Anode: Lithium metal (99.9% purity, 500 μm thickness)
        Cathode: LiCoO2 (active material loading 10 mg/cm², 100 μm thickness)
        Separator: Celgard 2320 (PP, 25 μm thickness, 50% porosity)
        Electrolyte: 1M LiPF6 in EC:DMC (1:1 v/v)
        
        Electrochemical testing:
        - Temperature: 25°C
        - Voltage window: 2.5-4.3V vs Li/Li⁺
        - Cycling rate: 0.5C
        - Protocol: GITT measurements
        - Total cycles: 100
        - Current density: 0.5 mA/cm²
        """
        result = battery_parser.parse_battery_structure(text)

        assert result.cell_info.cell_type == 'HALF_CELL'
        assert result.cell_info.anode == 'Li-metal'
        assert result.cell_info.cathode == 'LiCoO2'
        assert result.separator.material == 'Celgard 2320'
        assert len(result.test_conditions) > 0
        assert result.confidence > 0.7

    def test_nmc_full_cell_description(self, battery_parser):
        """Test NMC full-cell description"""
        text = """
        A prototype cell was fabricated using:
        - Negative electrode: Graphite-C (synthetic graphite coated with carbon, 5 mg/cm²)
        - Separator: Asahi Kasei microporous membrane (30 μm)
        - Positive electrode: NMC811 cathode (15 mg/cm²)
        
        Testing conditions:
        Rate capability test at 0.1C, 0.5C, 1C
        Temperature range: 25°C
        Voltage: 3.0-4.3V vs Li/Li⁺
        Protocol: CCCV charging, CC discharging
        """
        result = battery_parser.parse_battery_structure(text)

        assert result.cell_info.anode == 'Graphite-C'
        assert result.cell_info.cathode == 'NMC'
        assert result.separator.material is not None

    def test_lfp_battery_description(self, battery_parser):
        """Test LFP battery description"""
        text = """
        A LiFePO4 half-cell was tested:
        Anode: Li metal (500 μm)
        Cathode: LFP coated with Al2O3 (10 mg/cm², 100 μm)
        Separator: Glass fiber (500 μm thick)
        
        Testing at 55°C, voltage window 2.0-4.0V
        Cycled at 1C for 500 cycles
        """
        result = battery_parser.parse_battery_structure(text)

        assert result.cell_info.cathode == 'LFP'
        assert result.electrodes.cathode_doping == 'Al2O3'
