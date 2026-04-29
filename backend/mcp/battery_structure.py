"""
Battery Structure Parser - 电池结构解析器

Extracts battery cell configurations, test conditions, electrode materials,
and separator information from research paper text.

Author: Phase 2.5 Implementation
Version: 1.0.0
"""

import re
from dataclasses import dataclass, field
from enum import Enum
from typing import Optional, List, Dict, Tuple


# ============================================================================
# ENUMS & TYPE DEFINITIONS
# ============================================================================

class CellType(Enum):
    """Battery cell type enumeration"""
    HALF_CELL = "half_cell"
    FULL_CELL = "full_cell"
    SYMMETRIC = "symmetric"
    POUCH_CELL = "pouch_cell"
    COIN_CELL = "coin_cell"
    UNKNOWN = "unknown"


class TestProtocol(Enum):
    """Common test protocols"""
    GITT = "gitt"
    EIS = "eis"
    CC_CV = "cc_cv"
    RATE_CAPABILITY = "rate_capability"
    TEMPERATURE_CYCLING = "temperature_cycling"
    CYCLING = "cycling"
    OTHER = "other"


# ============================================================================
# DATACLASS DEFINITIONS
# ============================================================================

@dataclass
class ElectrodeMaterial:
    """Electrode material information"""
    cathode: str
    anode: str
    cathode_composition: Optional[str] = None
    anode_composition: Optional[str] = None
    cathode_thickness: Optional[float] = None  # in μm
    anode_thickness: Optional[float] = None    # in μm
    cathode_density: Optional[float] = None
    anode_density: Optional[float] = None
    cathode_mass_loading: Optional[float] = None  # mg/cm²
    anode_mass_loading: Optional[float] = None    # mg/cm²
    cathode_doping: Optional[str] = None
    anode_doping: Optional[str] = None
    confidence: float = 0.0

    def to_dict(self) -> dict:
        """Convert to dictionary"""
        return {
            'cathode': self.cathode,
            'anode': self.anode,
            'cathode_composition': self.cathode_composition,
            'anode_composition': self.anode_composition,
            'cathode_thickness': self.cathode_thickness,
            'anode_thickness': self.anode_thickness,
            'cathode_mass_loading': self.cathode_mass_loading,
            'anode_mass_loading': self.anode_mass_loading,
            'cathode_doping': self.cathode_doping,
            'anode_doping': self.anode_doping,
            'confidence': self.confidence,
        }


@dataclass
class Separator:
    """Separator material information"""
    material: str
    material_type: Optional[str] = None  # PP, PE, Ceramic, Glass Fiber, etc.
    thickness: Optional[float] = None  # in μm
    porosity: Optional[float] = None  # in percentage
    manufacturer: Optional[str] = None
    confidence: float = 0.0

    def to_dict(self) -> dict:
        """Convert to dictionary"""
        return {
            'material': self.material,
            'material_type': self.material_type,
            'thickness': self.thickness,
            'porosity': self.porosity,
            'manufacturer': self.manufacturer,
            'confidence': self.confidence,
        }


@dataclass
class TestCondition:
    """Test condition information"""
    temperature: Optional[str] = None
    temperature_min: Optional[float] = None
    temperature_max: Optional[float] = None
    voltage_window: Optional[str] = None
    voltage_min: Optional[float] = None
    voltage_max: Optional[float] = None
    cycle_rate: Optional[str] = None
    protocol: Optional[str] = None
    cycle_number: Optional[int] = None
    current_density: Optional[float] = None  # mA/cm²
    confidence: float = 0.0

    def to_dict(self) -> dict:
        """Convert to dictionary"""
        return {
            'temperature': self.temperature,
            'temperature_min': self.temperature_min,
            'temperature_max': self.temperature_max,
            'voltage_window': self.voltage_window,
            'voltage_min': self.voltage_min,
            'voltage_max': self.voltage_max,
            'cycle_rate': self.cycle_rate,
            'protocol': self.protocol,
            'cycle_number': self.cycle_number,
            'current_density': self.current_density,
            'confidence': self.confidence,
        }


@dataclass
class BatteryCell:
    """Battery cell configuration"""
    cell_type: str
    anode: str
    cathode: str
    separator: Optional[str] = None
    electrolyte: Optional[str] = None
    configuration: Optional[str] = None
    assembly_procedure: Optional[str] = None
    confidence: float = 0.0

    def to_dict(self) -> dict:
        """Convert to dictionary"""
        return {
            'cell_type': self.cell_type,
            'anode': self.anode,
            'cathode': self.cathode,
            'separator': self.separator,
            'electrolyte': self.electrolyte,
            'configuration': self.configuration,
            'assembly_procedure': self.assembly_procedure,
            'confidence': self.confidence,
        }


@dataclass
class BatteryStructureResult:
    """Complete battery structure parsing result"""
    cell_info: BatteryCell
    electrodes: ElectrodeMaterial
    separator: Separator
    test_conditions: List[TestCondition] = field(default_factory=list)
    confidence: float = 0.0
    identified_sections: List[str] = field(default_factory=list)
    error_message: Optional[str] = None

    def to_dict(self) -> dict:
        """Convert to dictionary for JSON serialization"""
        return {
            'cell_info': self.cell_info.to_dict(),
            'electrodes': self.electrodes.to_dict(),
            'separator': self.separator.to_dict(),
            'test_conditions': [tc.to_dict() for tc in self.test_conditions],
            'confidence': self.confidence,
            'identified_sections': self.identified_sections,
            'error_message': self.error_message,
        }


# ============================================================================
# MATERIAL DATABASES
# ============================================================================

CATHODE_MATERIALS_DB = {
    'LiCoO2': {
        'full_name': 'Lithium Cobalt Oxide',
        'abbreviations': ['LCO', 'LiCoO2'],
        'aliases': ['lithium cobalt oxide', 'cobalt oxide'],
    },
    'NMC': {
        'full_name': 'Nickel-Manganese-Cobalt Oxide',
        'abbreviations': ['NMC', 'NMC111', 'NMC532', 'NMC622', 'NMC811'],
        'aliases': ['nickel manganese cobalt', 'NMC oxide', 'layered oxide'],
    },
    'NCMA': {
        'full_name': 'Nickel-Cobalt-Manganese-Aluminum Oxide',
        'abbreviations': ['NCMA'],
        'aliases': ['nickel cobalt manganese aluminum'],
    },
    'NCA': {
        'full_name': 'Nickel-Cobalt-Aluminum Oxide',
        'abbreviations': ['NCA'],
        'aliases': ['nickel cobalt aluminum', 'NCA oxide'],
    },
    'LFP': {
        'full_name': 'Lithium Iron Phosphate',
        'abbreviations': ['LFP', 'LiFePO4'],
        'aliases': ['iron phosphate', 'LFP cathode', 'phosphate'],
    },
    'LMFO': {
        'full_name': 'Lithium Manganese Iron Oxide',
        'abbreviations': ['LMFO'],
        'aliases': ['manganese iron oxide'],
    },
    'LFMP': {
        'full_name': 'Lithium Iron Manganese Phosphate',
        'abbreviations': ['LFMP'],
        'aliases': ['iron manganese phosphate'],
    },
    'LMO': {
        'full_name': 'Lithium Manganese Oxide',
        'abbreviations': ['LMO', 'LiMn2O4'],
        'aliases': ['manganese oxide', 'spinel'],
    },
    'LTO': {
        'full_name': 'Lithium Titanium Oxide',
        'abbreviations': ['LTO', 'Li4Ti5O12'],
        'aliases': ['titanium oxide', 'zero-strain'],
    },
    'NCM': {
        'full_name': 'Nickel-Cobalt-Manganese Oxide',
        'abbreviations': ['NCM'],
        'aliases': ['layered oxides'],
    },
}

ANODE_MATERIALS_DB = {
    'Graphite': {
        'full_name': 'Graphite',
        'abbreviations': ['C', 'Gr', 'Graphite'],
        'aliases': ['graphitic carbon', 'graphite anode', 'carbon'],
    },
    'Graphite-C': {
        'full_name': 'Carbon-coated Graphite',
        'abbreviations': ['Graphite-C', 'C-coated graphite'],
        'aliases': ['carbon-coated', 'coated graphite'],
    },
    'Si': {
        'full_name': 'Silicon',
        'abbreviations': ['Si'],
        'aliases': ['silicon anode', 'Si anode'],
    },
    'Si/C': {
        'full_name': 'Silicon-Carbon Composite',
        'abbreviations': ['Si/C', 'SiC'],
        'aliases': ['silicon composite', 'Si-C composite'],
    },
    'Li-metal': {
        'full_name': 'Lithium Metal',
        'abbreviations': ['Li', 'Li metal'],
        'aliases': ['lithium anode', 'metallic lithium'],
    },
    'Li-In': {
        'full_name': 'Lithium-Indium Alloy',
        'abbreviations': ['Li-In'],
        'aliases': ['lithium indium'],
    },
    'Li-Sn': {
        'full_name': 'Lithium-Tin Alloy',
        'abbreviations': ['Li-Sn'],
        'aliases': ['lithium tin'],
    },
    'Li-Sb': {
        'full_name': 'Lithium-Antimony Alloy',
        'abbreviations': ['Li-Sb'],
        'aliases': ['lithium antimony'],
    },
    'Sn': {
        'full_name': 'Tin',
        'abbreviations': ['Sn'],
        'aliases': ['tin anode'],
    },
    'Sn/C': {
        'full_name': 'Tin-Carbon Composite',
        'abbreviations': ['Sn/C', 'SnC'],
        'aliases': ['tin composite', 'Sn-C composite'],
    },
    'Hard Carbon': {
        'full_name': 'Hard Carbon',
        'abbreviations': ['HC', 'Hard Carbon'],
        'aliases': ['hard carbon', 'disordered carbon'],
    },
    'Soft Carbon': {
        'full_name': 'Soft Carbon',
        'abbreviations': ['SC', 'Soft Carbon'],
        'aliases': ['soft carbon', 'graphitizable carbon'],
    },
}

SEPARATOR_MATERIALS_DB = {
    'Celgard 2320': {
        'material_type': 'PP',
        'manufacturer': 'Celgard',
        'thickness_range': (20, 30),
        'porosity_range': (30, 50),
    },
    'Asahi Kasei': {
        'material_type': 'PE',
        'manufacturer': 'Asahi Kasei',
        'thickness_range': (20, 50),
        'porosity_range': (40, 60),
    },
    'Toray': {
        'material_type': 'PP/PE',
        'manufacturer': 'Toray',
        'thickness_range': (15, 40),
        'porosity_range': (30, 55),
    },
    'Glass Fiber': {
        'material_type': 'Glass Fiber',
        'manufacturer': 'Various',
        'thickness_range': (200, 1000),
        'porosity_range': (60, 90),
    },
    'Ceramic': {
        'material_type': 'Ceramic (Al2O3)',
        'manufacturer': 'Various',
        'thickness_range': (50, 300),
        'porosity_range': (40, 70),
    },
    'Polypropylene': {
        'material_type': 'PP',
        'manufacturer': 'Various',
        'thickness_range': (20, 50),
        'porosity_range': (30, 60),
    },
    'Polyethylene': {
        'material_type': 'PE',
        'manufacturer': 'Various',
        'thickness_range': (20, 50),
        'porosity_range': (40, 70),
    },
}

DOPANT_COATINGS_DB = {
    'ZrO2': {'full_name': 'Zirconia', 'abbreviations': ['ZrO2']},
    'Al2O3': {'full_name': 'Alumina', 'abbreviations': ['Al2O3']},
    'MgO': {'full_name': 'Magnesia', 'abbreviations': ['MgO']},
    'TiO2': {'full_name': 'Titania', 'abbreviations': ['TiO2']},
    'SiO2': {'full_name': 'Silica', 'abbreviations': ['SiO2']},
    'Carbon': {'full_name': 'Carbon', 'abbreviations': ['C', 'Carbon']},
    'NiO': {'full_name': 'Nickel Oxide', 'abbreviations': ['NiO']},
    'CoO': {'full_name': 'Cobalt Oxide', 'abbreviations': ['CoO']},
    'LiPO2F2': {'full_name': 'Lithium Phosphate Fluoride', 'abbreviations': ['LiPO2F2']},
}

# ============================================================================
# REGEX PATTERNS FOR EXTRACTION
# ============================================================================

TEMPERATURE_PATTERNS = [
    r'(\d+)\s*°C',  # 25°C
    r'(\d+)\s*-\s*(\d+)\s*°C',  # 25-50°C or 25 - 50°C
    r'(-?\d+)\s*~\s*(-?\d+)\s*°C',  # -20 ~ 60°C
    r'room\s+temperature',  # room temperature
    r'ambient',  # ambient temperature
]

VOLTAGE_PATTERNS = [
    r'(\d+\.?\d*)\s*-\s*(\d+\.?\d*)\s*V',  # 2.5-4.3V
    r'(\d+\.?\d*)\s*~\s*(\d+\.?\d*)\s*V',  # 2.5 ~ 4.3V
    r'(\d+\.?\d*)\s*to\s*(\d+\.?\d*)\s*V',  # 2.5 to 4.3V
]

CYCLE_RATE_PATTERNS = [
    r'(\d+\.?\d*)\s*[CcΒ](?!\w)',  # 0.1C, 1C, 5C
    r'(\d+\.?\d*)\s*mA\s*(?:cm|g)[\s\-]?[23]',  # 100 mA/g, 0.5 mA cm⁻²
]

THICKNESS_PATTERNS = [
    r'(\d+\.?\d*)\s*μm',  # 25 μm
    r'(\d+\.?\d*)\s*um',  # 25 um
    r'(\d+\.?\d*)\s*nm',  # 100 nm
    r'(\d+\.?\d*)\s*mm',  # 0.05 mm
]

MASS_LOADING_PATTERNS = [
    r'(\d+\.?\d*)\s*mg\s*(?:cm|g)[\s\-]?[23]',  # 10 mg/cm²
    r'(\d+\.?\d*)\s*mg\s*cm[\s\-]?²',  # 10 mg cm⁻²
    r'mass\s+loading\s+(?:of\s+)?(\d+\.?\d*)',  # mass loading of 10
]

CYCLE_NUMBER_PATTERNS = [
    r'(\d+)\s*cycles?',  # 100 cycles
    r'cycled?\s+(?:for\s+)?(\d+)\s*times?',  # cycled 100 times
    r'(?:up\s+to|after)\s+(\d+)\s*cycles?',  # after 100 cycles
]


# ============================================================================
# EXTRACTOR CLASSES
# ============================================================================

class CellConfigExtractor:
    """Extract battery cell configuration (type, electrodes, etc.)"""

    def extract(self, text: str) -> Tuple[BatteryCell, float]:
        """Extract cell configuration from text"""
        cell_type = self._identify_cell_type(text)
        anode = self._extract_anode(text)
        cathode = self._extract_cathode(text)
        separator = self._extract_separator(text)
        configuration = self._extract_configuration(text)

        confidence = self._calculate_confidence(
            cell_type, anode, cathode, separator
        )

        cell = BatteryCell(
            cell_type=cell_type,
            anode=anode,
            cathode=cathode,
            separator=separator,
            configuration=configuration,
            confidence=confidence,
        )

        return cell, confidence

    def _identify_cell_type(self, text: str) -> str:
        """Identify battery cell type"""
        text_lower = text.lower()

        if 'half-cell' in text_lower or 'half cell' in text_lower:
            return 'HALF_CELL'
        elif 'full cell' in text_lower or 'full-cell' in text_lower:
            return 'FULL_CELL'
        elif 'symmetric' in text_lower:
            return 'SYMMETRIC'
        elif 'pouch' in text_lower:
            return 'POUCH_CELL'
        elif 'coin' in text_lower or 'CR2032' in text:
            return 'COIN_CELL'

        # Infer from structure notation (anode|separator|cathode)
        if '|' in text:
            parts = [p.strip() for p in text.split('|')]
            if len(parts) == 3:
                return 'HALF_CELL'
            elif len(parts) == 4:
                return 'FULL_CELL'

        return 'UNKNOWN'

    def _extract_anode(self, text: str) -> str:
        """Extract anode material"""
        for material_name, material_info in ANODE_MATERIALS_DB.items():
            if self._find_in_text(text, material_name, material_info):
                return material_name
        return 'Unknown'

    def _extract_cathode(self, text: str) -> str:
        """Extract cathode material"""
        for material_name, material_info in CATHODE_MATERIALS_DB.items():
            if self._find_in_text(text, material_name, material_info):
                return material_name
        return 'Unknown'

    def _extract_separator(self, text: str) -> Optional[str]:
        """Extract separator material"""
        for material_name in SEPARATOR_MATERIALS_DB.keys():
            if material_name in text or material_name.lower() in text.lower():
                return material_name
        return None

    def _extract_configuration(self, text: str) -> Optional[str]:
        """Extract cell configuration description"""
        # Look for pipe-separated configuration
        if '|' in text:
            # Find the configuration string
            for line in text.split('\n'):
                if '|' in line:
                    config = line.strip()
                    if len(config) < 200:  # Reasonable length
                        return config
        return None

    @staticmethod
    def _find_in_text(text: str, name: str, info: dict) -> bool:
        """Check if material is mentioned in text"""
        text_lower = text.lower()
        name_lower = name.lower()

        if name_lower in text_lower:
            return True

        for abbr in info.get('abbreviations', []):
            if abbr.lower() in text_lower:
                return True

        for alias in info.get('aliases', []):
            if alias.lower() in text_lower:
                return True

        return False

    @staticmethod
    def _calculate_confidence(
        cell_type: str, anode: str, cathode: str, separator: Optional[str]
    ) -> float:
        """Calculate confidence score"""
        confidence = 0.6
        if cell_type != 'UNKNOWN':
            confidence += 0.15
        if anode != 'Unknown':
            confidence += 0.1
        if cathode != 'Unknown':
            confidence += 0.1
        if separator is not None:
            confidence += 0.05
        return min(confidence, 1.0)


class TestConditionExtractor:
    """Extract test conditions (temperature, voltage, rate, protocol)"""

    def extract(self, text: str) -> Tuple[List[TestCondition], float]:
        """Extract test conditions from text"""
        conditions = []

        # Extract temperature
        temps = self._extract_temperature(text)
        # Extract voltage window
        voltages = self._extract_voltage(text)
        # Extract cycle rate
        rates = self._extract_cycle_rate(text)
        # Extract protocol
        protocols = self._extract_protocol(text)
        # Extract cycle number
        cycles = self._extract_cycle_number(text)
        # Extract current density
        currents = self._extract_current_density(text)

        # Combine into TestCondition objects
        max_items = max(
            len(temps), len(voltages), len(rates), len(protocols),
            len(cycles), len(currents)
        )

        for i in range(max_items):
            tc = TestCondition(
                temperature=temps[i] if i < len(temps) else None,
                voltage_window=voltages[i] if i < len(voltages) else None,
                cycle_rate=rates[i] if i < len(rates) else None,
                protocol=protocols[i] if i < len(protocols) else None,
                cycle_number=cycles[i] if i < len(cycles) else None,
                current_density=currents[i] if i < len(currents) else None,
                confidence=0.85,
            )
            conditions.append(tc)

        if not conditions:
            conditions.append(TestCondition(confidence=0.0))

        return conditions, 0.85 if conditions else 0.0

    def _extract_temperature(self, text: str) -> List[str]:
        """Extract temperature values"""
        temperatures = []
        for pattern in TEMPERATURE_PATTERNS:
            matches = re.findall(pattern, text, re.IGNORECASE)
            if matches:
                for match in matches:
                    if isinstance(match, tuple):
                        temperatures.append(f"{match[0]}-{match[1]}°C")
                    else:
                        if 'room' in match.lower() or 'ambient' in match.lower():
                            temperatures.append("25°C")
                        else:
                            temperatures.append(f"{match}°C")
        return temperatures

    def _extract_voltage(self, text: str) -> List[str]:
        """Extract voltage window"""
        voltages = []
        for pattern in VOLTAGE_PATTERNS:
            matches = re.findall(pattern, text)
            if matches:
                for match in matches:
                    if isinstance(match, tuple):
                        voltages.append(f"{match[0]}-{match[1]}V")
                    else:
                        voltages.append(f"{match}V")
        return voltages

    def _extract_cycle_rate(self, text: str) -> List[str]:
        """Extract cycle rate"""
        rates = []
        for pattern in CYCLE_RATE_PATTERNS:
            matches = re.findall(pattern, text)
            if matches:
                for match in matches:
                    if isinstance(match, str):
                        rates.append(f"{match}C")
                    else:
                        rates.append(f"{match}C")
        return rates

    def _extract_protocol(self, text: str) -> List[str]:
        """Extract test protocol"""
        protocols = []
        protocol_names = [
            ('GITT', 'Galvanostatic Intermittent Titration'),
            ('EIS', 'Electrochemical Impedance'),
            ('CC-CV', 'Constant Current Constant Voltage'),
            ('CCCV', 'Constant Current Constant Voltage'),
        ]

        for abbr, full_name in protocol_names:
            if abbr in text or full_name.lower() in text.lower():
                protocols.append(abbr)

        if 'rate capability' in text.lower():
            protocols.append('RATE_CAPABILITY')
        if 'temperature' in text.lower() and 'cycling' in text.lower():
            protocols.append('TEMPERATURE_CYCLING')

        return protocols

    def _extract_cycle_number(self, text: str) -> List[int]:
        """Extract number of cycles"""
        cycles = []
        for pattern in CYCLE_NUMBER_PATTERNS:
            matches = re.findall(pattern, text)
            if matches:
                for match in matches:
                    try:
                        cycles.append(int(match))
                    except (ValueError, TypeError):
                        pass
        return cycles

    def _extract_current_density(self, text: str) -> List[float]:
        """Extract current density in mA/cm²"""
        currents = []
        pattern = r'(\d+\.?\d*)\s*mA\s*(?:cm|g)[\s\-]?[23]?'
        matches = re.findall(pattern, text)
        if matches:
            for match in matches:
                try:
                    currents.append(float(match))
                except (ValueError, TypeError):
                    pass
        return currents


class ElectrodeExtractor:
    """Extract electrode material details (composition, thickness, loading)"""

    def extract(self, text: str, cathode: str, anode: str) -> Tuple[ElectrodeMaterial, float]:
        """Extract electrode details"""
        cathode_comp = self._extract_composition(text, cathode)
        anode_comp = self._extract_composition(text, anode)

        cathode_thick = self._extract_thickness(text, 'cathode')
        anode_thick = self._extract_thickness(text, 'anode')

        cathode_loading = self._extract_mass_loading(text, 'cathode')
        anode_loading = self._extract_mass_loading(text, 'anode')

        cathode_doping = self._extract_doping(text, cathode)
        anode_doping = self._extract_doping(text, anode)

        confidence = self._calculate_confidence(
            cathode_comp, anode_comp, cathode_thick, anode_thick,
            cathode_loading, anode_loading
        )

        electrode = ElectrodeMaterial(
            cathode=cathode,
            anode=anode,
            cathode_composition=cathode_comp,
            anode_composition=anode_comp,
            cathode_thickness=cathode_thick,
            anode_thickness=anode_thick,
            cathode_mass_loading=cathode_loading,
            anode_mass_loading=anode_loading,
            cathode_doping=cathode_doping,
            anode_doping=anode_doping,
            confidence=confidence,
        )

        return electrode, confidence

    def _extract_composition(self, text: str, material: str) -> Optional[str]:
        """Extract material composition (e.g., "90% NMC + 10% carbon")"""
        # Look for percentage-based compositions near material mention
        material_lower = material.lower()
        lines = text.split('\n')

        for i, line in enumerate(lines):
            if material_lower in line.lower():
                # Check for percentage patterns
                percent_pattern = r'(\d+\.?\d*)\s*%|(\d+\.?\d*)\s*wt\.?%|(\d+\.?\d*)\s*vol\.?%'
                matches = re.findall(percent_pattern, line)
                if matches:
                    return line.strip()

        return None

    def _extract_thickness(self, text: str, electrode_type: str) -> Optional[float]:
        """Extract electrode thickness"""
        electrode_lower = electrode_type.lower()
        lines = text.split('\n')

        for line in lines:
            if electrode_lower in line.lower():
                for pattern in THICKNESS_PATTERNS:
                    match = re.search(pattern, line)
                    if match:
                        try:
                            return float(match.group(1))
                        except (ValueError, IndexError):
                            pass

        return None

    def _extract_mass_loading(self, text: str, electrode_type: str) -> Optional[float]:
        """Extract mass loading (mg/cm²)"""
        electrode_lower = electrode_type.lower()
        lines = text.split('\n')

        for line in lines:
            if electrode_lower in line.lower():
                for pattern in MASS_LOADING_PATTERNS:
                    match = re.search(pattern, line)
                    if match:
                        try:
                            return float(match.group(1))
                        except (ValueError, IndexError):
                            pass

        return None

    def _extract_doping(self, text: str, material: str) -> Optional[str]:
        """Extract doping or coating information"""
        material_lower = material.lower()

        for dopant_name in DOPANT_COATINGS_DB.keys():
            dopant_lower = dopant_name.lower()
            # Check for "dopant-coated material" or "material doped with dopant"
            if material_lower in text.lower():
                if dopant_lower in text.lower():
                    # Look nearby
                    for line in text.split('\n'):
                        if material_lower in line.lower() and dopant_lower in line.lower():
                            return dopant_name
        return None

    @staticmethod
    def _calculate_confidence(
        cathode_comp: Optional[str], anode_comp: Optional[str],
        cathode_thick: Optional[float], anode_thick: Optional[float],
        cathode_loading: Optional[float], anode_loading: Optional[float]
    ) -> float:
        """Calculate confidence score"""
        confidence = 0.5
        if cathode_comp is not None:
            confidence += 0.1
        if anode_comp is not None:
            confidence += 0.1
        if cathode_thick is not None:
            confidence += 0.1
        if anode_thick is not None:
            confidence += 0.1
        if cathode_loading is not None:
            confidence += 0.05
        if anode_loading is not None:
            confidence += 0.05
        return min(confidence, 1.0)


class SeparatorExtractor:
    """Extract separator material information"""

    def extract(self, text: str) -> Tuple[Separator, float]:
        """Extract separator information"""
        material = self._extract_separator_material(text)
        material_type = self._extract_material_type(text, material)
        thickness = self._extract_separator_thickness(text)
        porosity = self._extract_porosity(text)
        manufacturer = self._extract_manufacturer(text, material)

        confidence = self._calculate_confidence(
            material, material_type, thickness, porosity
        )

        separator = Separator(
            material=material,
            material_type=material_type,
            thickness=thickness,
            porosity=porosity,
            manufacturer=manufacturer,
            confidence=confidence,
        )

        return separator, confidence

    def _extract_separator_material(self, text: str) -> str:
        """Extract separator material name"""
        for material_name in SEPARATOR_MATERIALS_DB.keys():
            if material_name in text or material_name.lower() in text.lower():
                return material_name

        # Check for material types
        for material_type in ['PP', 'PE', 'Glass Fiber', 'Ceramic', 'Polymer']:
            if material_type in text or material_type.lower() in text.lower():
                return material_type

        return 'Unknown'

    def _extract_material_type(self, text: str, material: str) -> Optional[str]:
        """Extract separator material type (PP, PE, etc.)"""
        if material in SEPARATOR_MATERIALS_DB:
            return SEPARATOR_MATERIALS_DB[material].get('material_type')

        for mat_type in ['PP', 'PE', 'Glass Fiber', 'Ceramic', 'Polymer']:
            if mat_type in text or mat_type.lower() in text.lower():
                return mat_type

        return None

    def _extract_separator_thickness(self, text: str) -> Optional[float]:
        """Extract separator thickness"""
        if 'separator' in text.lower():
            # Look in lines with separator mentioned
            for line in text.split('\n'):
                if 'separator' in line.lower():
                    for pattern in THICKNESS_PATTERNS:
                        match = re.search(pattern, line)
                        if match:
                            try:
                                return float(match.group(1))
                            except (ValueError, IndexError):
                                pass
        return None

    def _extract_porosity(self, text: str) -> Optional[float]:
        """Extract separator porosity"""
        porosity_pattern = r'porosity\s+(?:of\s+)?(\d+\.?\d*)\s*%?'
        match = re.search(porosity_pattern, text, re.IGNORECASE)
        if match:
            try:
                return float(match.group(1))
            except (ValueError, IndexError):
                pass
        return None

    def _extract_manufacturer(self, text: str, material: str) -> Optional[str]:
        """Extract separator manufacturer"""
        if material in SEPARATOR_MATERIALS_DB:
            return SEPARATOR_MATERIALS_DB[material].get('manufacturer')
        return None

    @staticmethod
    def _calculate_confidence(
        material: str, material_type: Optional[str],
        thickness: Optional[float], porosity: Optional[float]
    ) -> float:
        """Calculate confidence score"""
        confidence = 0.5
        if material != 'Unknown':
            confidence += 0.2
        if material_type is not None:
            confidence += 0.15
        if thickness is not None:
            confidence += 0.1
        if porosity is not None:
            confidence += 0.05
        return min(confidence, 1.0)


class ParameterExtractor:
    """Extract numerical parameters from text"""

    def extract(self, text: str) -> Dict[str, any]:
        """Extract all numerical parameters"""
        params = {
            'mass_loadings': self._extract_mass_loadings(text),
            'thicknesses': self._extract_thicknesses(text),
            'current_densities': self._extract_current_densities(text),
            'cycle_numbers': self._extract_cycle_numbers(text),
            'temperatures': self._extract_temperatures(text),
        }
        return params

    def _extract_mass_loadings(self, text: str) -> Dict[str, float]:
        """Extract all mass loading values"""
        loadings = {}
        for pattern in MASS_LOADING_PATTERNS:
            matches = re.finditer(pattern, text)
            for i, match in enumerate(matches):
                try:
                    value = float(match.group(1))
                    loadings[f'loading_{i}'] = value
                except (ValueError, IndexError):
                    pass
        return loadings

    def _extract_thicknesses(self, text: str) -> Dict[str, float]:
        """Extract all thickness values"""
        thicknesses = {}
        for pattern in THICKNESS_PATTERNS:
            matches = re.finditer(pattern, text)
            for i, match in enumerate(matches):
                try:
                    value = float(match.group(1))
                    thicknesses[f'thickness_{i}'] = value
                except (ValueError, IndexError):
                    pass
        return thicknesses

    def _extract_current_densities(self, text: str) -> List[float]:
        """Extract current density values"""
        currents = []
        pattern = r'(\d+\.?\d*)\s*mA\s*(?:cm|g)[\s\-]?[23]?'
        matches = re.findall(pattern, text)
        for match in matches:
            try:
                currents.append(float(match))
            except (ValueError, TypeError):
                pass
        return currents

    def _extract_cycle_numbers(self, text: str) -> List[int]:
        """Extract cycle count values"""
        cycles = []
        for pattern in CYCLE_NUMBER_PATTERNS:
            matches = re.findall(pattern, text)
            for match in matches:
                try:
                    cycles.append(int(match))
                except (ValueError, TypeError):
                    pass
        return cycles

    def _extract_temperatures(self, text: str) -> List[str]:
        """Extract temperature values"""
        temps = []
        for pattern in TEMPERATURE_PATTERNS:
            matches = re.findall(pattern, text, re.IGNORECASE)
            for match in matches:
                if isinstance(match, tuple):
                    temps.append(f"{match[0]}-{match[1]}°C")
                else:
                    temps.append(str(match))
        return temps


# ============================================================================
# MAIN ORCHESTRATOR CLASS
# ============================================================================

class BatteryStructureParser:
    """Main orchestrator for battery structure parsing"""

    def __init__(self):
        """Initialize all extractors"""
        self.cell_config_extractor = CellConfigExtractor()
        self.test_condition_extractor = TestConditionExtractor()
        self.electrode_extractor = ElectrodeExtractor()
        self.separator_extractor = SeparatorExtractor()
        self.parameter_extractor = ParameterExtractor()

    def parse_battery_structure(self, text: str) -> BatteryStructureResult:
        """Parse complete battery structure from text"""
        try:
            identified_sections = []

            # Extract cell configuration
            cell_info, cell_confidence = self.cell_config_extractor.extract(text)
            if cell_confidence > 0.5:
                identified_sections.append('Cell Configuration')

            # Extract electrode materials
            electrode_info, electrode_confidence = self.electrode_extractor.extract(
                text, cell_info.cathode, cell_info.anode
            )

            # Extract separator
            separator_info, separator_confidence = self.separator_extractor.extract(text)
            if separator_confidence > 0.5:
                identified_sections.append('Separator')

            # Extract test conditions
            test_conditions, test_confidence = self.test_condition_extractor.extract(text)
            if test_confidence > 0.5:
                identified_sections.append('Test Conditions')

            # Calculate overall confidence
            overall_confidence = (
                cell_confidence * 0.3 +
                electrode_confidence * 0.25 +
                separator_confidence * 0.2 +
                test_confidence * 0.25
            )

            # Create result
            result = BatteryStructureResult(
                cell_info=cell_info,
                electrodes=electrode_info,
                separator=separator_info,
                test_conditions=test_conditions,
                confidence=overall_confidence,
                identified_sections=identified_sections,
                error_message=None,
            )

            return result

        except Exception as e:
            # Error handling
            result = BatteryStructureResult(
                cell_info=BatteryCell(
                    cell_type='UNKNOWN',
                    anode='Unknown',
                    cathode='Unknown',
                    confidence=0.0,
                ),
                electrodes=ElectrodeMaterial(
                    cathode='Unknown',
                    anode='Unknown',
                    confidence=0.0,
                ),
                separator=Separator(
                    material='Unknown',
                    confidence=0.0,
                ),
                test_conditions=[],
                confidence=0.0,
                identified_sections=[],
                error_message=str(e),
            )
            return result

    def extract_cell_configuration(self, text: str) -> BatteryCell:
        """Extract only cell configuration"""
        cell_info, _ = self.cell_config_extractor.extract(text)
        return cell_info

    def extract_test_conditions(self, text: str) -> List[TestCondition]:
        """Extract only test conditions"""
        conditions, _ = self.test_condition_extractor.extract(text)
        return conditions

    def extract_electrode_materials(self, text: str) -> ElectrodeMaterial:
        """Extract only electrode materials"""
        # First get the material types from cell config
        cell_info, _ = self.cell_config_extractor.extract(text)
        electrode_info, _ = self.electrode_extractor.extract(
            text, cell_info.cathode, cell_info.anode
        )
        return electrode_info

    def extract_separator_material(self, text: str) -> Separator:
        """Extract only separator material"""
        separator_info, _ = self.separator_extractor.extract(text)
        return separator_info

    def extract_parameters(self, text: str) -> Dict[str, any]:
        """Extract only numerical parameters"""
        return self.parameter_extractor.extract(text)
