"""
Battery Structure Parser - LangChain Tools

LangChain @tool decorators for battery structure parsing.
Enables integration with LLM-based workflows and agent systems.

Author: Phase 2.5 LangChain Tools Implementation
Version: 1.0.0
"""

from langchain.tools import tool
from typing import Optional, List, Dict

from backend.mcp.battery_structure import BatteryStructureParser


# Initialize parser
parser = BatteryStructureParser()


# ============================================================================
# LANGCHAIN TOOLS
# ============================================================================

@tool
def parse_battery_structure_text(text: str) -> dict:
    """
    Parse complete battery structure from research paper text.
    
    Extracts and identifies:
    - Battery cell type (half-cell, full-cell, symmetric, etc.)
    - Electrode materials (cathode, anode, composition, thickness, loading)
    - Separator information (type, thickness, porosity, material)
    - Test conditions (temperature, voltage, rate, protocols, cycles)
    - Overall confidence score
    
    Args:
        text (str): Battery description text from research paper
        
    Returns:
        dict: Comprehensive battery structure information including:
            - cell_info: Cell type, anode, cathode, separator
            - electrodes: Material details, thickness, loading, dopants
            - separator: Type, thickness, porosity, manufacturer
            - test_conditions: Temperature, voltage, rate, protocol
            - confidence: Overall confidence score (0-1)
            - identified_sections: List of extracted sections
            
    Example:
        >>> text = "The half-cell consisted of Li metal (500 μm) anode, ..."
        >>> result = parse_battery_structure_text(text)
        >>> result['data']['cell_info']['cell_type']
        'HALF_CELL'
        
    Note:
        Returns complete parsing result. Use specific extractors for
        individual component extraction.
    """
    result = parser.parse_battery_structure(text)
    return result.to_dict()


@tool
def extract_cell_configuration(text: str) -> dict:
    """
    Extract only battery cell configuration information.
    
    Identifies:
    - Cell type: HALF_CELL, FULL_CELL, SYMMETRIC, POUCH_CELL, COIN_CELL
    - Anode material: e.g., Lithium metal, Graphite, Silicon
    - Cathode material: e.g., LiCoO2, NMC, LFP
    - Separator material: e.g., Celgard 2320, Asahi Kasei
    - Cell configuration string: e.g., "Li | EC:DMC | LiCoO2"
    
    Args:
        text (str): Text describing battery cell configuration
        
    Returns:
        dict: Cell configuration with:
            - cell_type: Identified cell type
            - anode: Anode material
            - cathode: Cathode material
            - separator: Separator material if available
            - configuration: Configuration description string
            - confidence: Confidence score for extraction
            
    Example:
        >>> text = "Half-cell with Li metal anode and LiCoO2 cathode"
        >>> config = extract_cell_configuration(text)
        >>> config['cell_type']
        'HALF_CELL'
        
    Use this when you only need cell structure, not full testing data.
    """
    cell = parser.extract_cell_configuration(text)
    return cell.to_dict()


@tool
def extract_battery_test_conditions(text: str) -> dict:
    """
    Extract test condition information from battery research text.
    
    Identifies:
    - Temperature: Single value (25°C) or range (-20 ~ 60°C)
    - Voltage window: e.g., 2.5-4.3V vs Li/Li⁺
    - Cycle rate: C-rate values like 0.1C, 1C, 5C
    - Test protocol: GITT, EIS, CC-CV, Rate Capability, etc.
    - Cycle count: Number of cycles tested
    - Current density: e.g., 0.5 mA/cm²
    
    Args:
        text (str): Text describing battery testing conditions
        
    Returns:
        dict: List of test conditions with:
            - count: Number of condition sets found
            - data: List of test conditions, each with:
                - temperature: Temperature value(s)
                - voltage_window: Voltage range
                - cycle_rate: C-rate value
                - protocol: Test protocol name
                - cycle_number: Number of cycles
                - current_density: Current density in mA/cm²
                - confidence: Confidence of extraction
                
    Example:
        >>> text = "Testing at 25°C, 0.5C rate, 2.5-4.3V, 100 cycles"
        >>> conditions = extract_battery_test_conditions(text)
        >>> conditions['data'][0]['temperature']
        '25°C'
        
    Returns list of conditions to handle multiple test scenarios.
    """
    conditions = parser.extract_test_conditions(text)
    return {
        'count': len(conditions),
        'data': [tc.to_dict() for tc in conditions],
    }


@tool
def extract_battery_electrodes(text: str) -> dict:
    """
    Extract electrode material details from battery text.
    
    Identifies for both cathode and anode:
    - Material: e.g., LiCoO2, NMC, Graphite, Silicon
    - Composition: e.g., 90% NMC + 10% carbon
    - Thickness: in micrometers (μm)
    - Mass loading: in mg/cm²
    - Dopant/coating: e.g., ZrO2, Al2O3, carbon
    - Density information if available
    
    Args:
        text (str): Text describing electrode materials and properties
        
    Returns:
        dict: Electrode information with:
            - cathode: Cathode material name
            - anode: Anode material name
            - cathode_composition: Composition description
            - anode_composition: Composition description
            - cathode_thickness: Thickness in μm
            - anode_thickness: Thickness in μm
            - cathode_mass_loading: Loading in mg/cm²
            - anode_mass_loading: Loading in mg/cm²
            - cathode_doping: Dopant/coating material
            - anode_doping: Dopant/coating material
            - confidence: Confidence of extraction
            
    Example:
        >>> text = "LiCoO2 cathode (10 mg/cm², 100 μm), ZrO2-coated"
        >>> electrodes = extract_battery_electrodes(text)
        >>> electrodes['cathode']
        'LiCoO2'
        >>> electrodes['cathode_mass_loading']
        10.0
        
    Useful for analyzing electrode engineering and material science.
    """
    electrodes = parser.extract_electrode_materials(text)
    return electrodes.to_dict()


@tool
def extract_separator_material(text: str) -> dict:
    """
    Extract separator material information from battery text.
    
    Identifies:
    - Separator type: e.g., Celgard 2320, Asahi Kasei, Glass Fiber
    - Material class: PP, PE, Ceramic, Glass Fiber, Polymer
    - Thickness: in micrometers (μm)
    - Porosity: percentage
    - Manufacturer: if mentioned
    
    Args:
        text (str): Text describing separator material and properties
        
    Returns:
        dict: Separator information with:
            - material: Separator type/brand name
            - material_type: Material class (PP, PE, ceramic, etc.)
            - thickness: Thickness in μm
            - porosity: Porosity percentage
            - manufacturer: Manufacturer name if available
            - confidence: Confidence of extraction
            
    Example:
        >>> text = "Celgard 2320 separator, 25 μm thick, 50% porosity"
        >>> separator = extract_separator_material(text)
        >>> separator['material']
        'Celgard 2320'
        >>> separator['thickness']
        25.0
        
    Use for separator analysis and comparison across studies.
    """
    separator = parser.extract_separator_material(text)
    return separator.to_dict()


# ============================================================================
# TOOL REGISTRY
# ============================================================================

BATTERY_STRUCTURE_TOOLS = [
    parse_battery_structure_text,
    extract_cell_configuration,
    extract_battery_test_conditions,
    extract_battery_electrodes,
    extract_separator_material,
]

"""
LangChain Tools Summary:
Total Tools: 5

1. parse_battery_structure_text
   - Comprehensive parsing of all battery structure aspects
   - Returns: Complete BatteryStructureResult dict
   - Use: When you need full battery analysis

2. extract_cell_configuration
   - Focus on cell type and electrode materials
   - Returns: Cell configuration only
   - Use: For structural analysis

3. extract_battery_test_conditions
   - Focus on testing parameters
   - Returns: List of test conditions
   - Use: For analyzing experimental protocols

4. extract_battery_electrodes
   - Focus on electrode materials and properties
   - Returns: Electrode material details
   - Use: For material science analysis

5. extract_separator_material
   - Focus on separator properties
   - Returns: Separator specifications
   - Use: For separator engineering analysis

Integration Pattern:
These tools can be used individually or chained:
- Individual: Call one tool for specific information
- Chained: Use parse_battery_structure_text for comprehensive analysis,
         then use specific tools for deeper investigation

LLM Usage:
All tools are compatible with Claude, GPT-4, and other LLMs.
Provide text snippets from battery research papers.
System automatically extracts structured data.

Known Limitations:
- English text only (no Chinese/multi-language)
- Regex-based matching (not ML-based)
- Database-driven (limited to 70+ known materials)
- Best results with scientific/technical text
"""
