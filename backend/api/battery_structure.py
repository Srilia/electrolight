"""
Battery Structure Parser - REST API Endpoints

6 REST API endpoints for battery structure parsing functionality.
Follows FastAPI patterns established in Phase 2.1-2.4.

Author: Phase 2.5 API Implementation
Version: 1.0.0
"""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from typing import Optional, List
import traceback

from backend.mcp.battery_structure import (
    BatteryStructureParser,
    BatteryCell,
    ElectrodeMaterial,
    Separator,
    TestCondition,
)


# ============================================================================
# REQUEST/RESPONSE MODELS
# ============================================================================

class ParseBatteryStructureRequest(BaseModel):
    """Request model for battery structure parsing"""
    text: str = Field(..., description="Text to parse for battery structure")
    include_parameters: bool = Field(
        default=False,
        description="Whether to include extracted numerical parameters"
    )

    class Config:
        schema_extra = {
            "example": {
                "text": "The half-cell consisted of lithium metal as anode and LiCoO2 as cathode...",
                "include_parameters": True
            }
        }


class ExtractCellConfigRequest(BaseModel):
    """Request model for cell configuration extraction only"""
    text: str = Field(..., description="Text to extract cell configuration from")

    class Config:
        schema_extra = {
            "example": {
                "text": "Half-cell with Li-metal anode and LiCoO2 cathode..."
            }
        }


class ExtractTestConditionsRequest(BaseModel):
    """Request model for test condition extraction"""
    text: str = Field(..., description="Text to extract test conditions from")

    class Config:
        schema_extra = {
            "example": {
                "text": "Testing at 25°C with 0.5C rate and 2.5-4.3V window..."
            }
        }


class ExtractElectrodesRequest(BaseModel):
    """Request model for electrode extraction"""
    text: str = Field(..., description="Text to extract electrode information from")

    class Config:
        schema_extra = {
            "example": {
                "text": "LiCoO2 cathode (10 mg/cm²) and graphite anode (5 mg/cm²)..."
            }
        }


class ExtractSeparatorRequest(BaseModel):
    """Request model for separator extraction"""
    text: str = Field(..., description="Text to extract separator information from")

    class Config:
        schema_extra = {
            "example": {
                "text": "Celgard 2320 separator, 25 μm thick, 50% porosity..."
            }
        }


class HealthCheckResponse(BaseModel):
    """Response model for health check"""
    status: str = Field(..., description="Service status")
    version: str = Field(..., description="API version")
    ready: bool = Field(..., description="Whether service is ready")


class ErrorResponse(BaseModel):
    """Error response model"""
    error: str = Field(..., description="Error message")
    details: Optional[str] = Field(None, description="Additional error details")
    code: int = Field(..., description="Error code")


# ============================================================================
# ROUTER SETUP
# ============================================================================

router = APIRouter(prefix="/api/tools", tags=["battery_structure"])
parser = BatteryStructureParser()


# ============================================================================
# ENDPOINT HANDLERS
# ============================================================================

@router.post("/parse-battery-structure", response_model=dict)
async def parse_battery_structure(request: ParseBatteryStructureRequest):
    """
    Parse complete battery structure from text.
    
    Extracts cell configuration, electrodes, separator, and test conditions.
    Returns comprehensive battery structure information.
    
    Args:
        request: ParseBatteryStructureRequest with text and options
        
    Returns:
        Dictionary with parsed battery structure
        
    Raises:
        HTTPException: If parsing fails or input is invalid
    """
    try:
        if not request.text or len(request.text.strip()) == 0:
            raise HTTPException(
                status_code=400,
                detail="Text cannot be empty"
            )

        result = parser.parse_battery_structure(request.text)

        response_data = {
            "success": result.error_message is None,
            "data": result.to_dict(),
        }

        if request.include_parameters:
            params = parser.extract_parameters(request.text)
            response_data["parameters"] = params

        return response_data

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Error parsing battery structure: {str(e)}"
        )


@router.post("/extract-cell-config", response_model=dict)
async def extract_cell_config(request: ExtractCellConfigRequest):
    """
    Extract only cell configuration information.
    
    Identifies cell type (half-cell, full-cell, symmetric, etc.),
    anode, cathode, separator, and basic cell structure.
    
    Args:
        request: ExtractCellConfigRequest with text
        
    Returns:
        Dictionary with cell configuration data
    """
    try:
        if not request.text or len(request.text.strip()) == 0:
            raise HTTPException(
                status_code=400,
                detail="Text cannot be empty"
            )

        cell = parser.extract_cell_configuration(request.text)

        return {
            "success": True,
            "data": cell.to_dict(),
        }

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Error extracting cell configuration: {str(e)}"
        )


@router.post("/extract-test-conditions", response_model=dict)
async def extract_test_conditions(request: ExtractTestConditionsRequest):
    """
    Extract test conditions from text.
    
    Identifies temperature, voltage window, cycling rate, protocols,
    cycle numbers, and current density.
    
    Args:
        request: ExtractTestConditionsRequest with text
        
    Returns:
        Dictionary with test conditions list
    """
    try:
        if not request.text or len(request.text.strip()) == 0:
            raise HTTPException(
                status_code=400,
                detail="Text cannot be empty"
            )

        conditions = parser.extract_test_conditions(request.text)

        return {
            "success": True,
            "count": len(conditions),
            "data": [tc.to_dict() for tc in conditions],
        }

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Error extracting test conditions: {str(e)}"
        )


@router.post("/extract-electrodes", response_model=dict)
async def extract_electrodes(request: ExtractElectrodesRequest):
    """
    Extract electrode material information.
    
    Identifies cathode and anode materials, compositions, thickness,
    mass loading, and dopings/coatings.
    
    Args:
        request: ExtractElectrodesRequest with text
        
    Returns:
        Dictionary with electrode material data
    """
    try:
        if not request.text or len(request.text.strip()) == 0:
            raise HTTPException(
                status_code=400,
                detail="Text cannot be empty"
            )

        electrode = parser.extract_electrode_materials(request.text)

        return {
            "success": True,
            "data": electrode.to_dict(),
        }

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Error extracting electrode materials: {str(e)}"
        )


@router.post("/extract-separator", response_model=dict)
async def extract_separator(request: ExtractSeparatorRequest):
    """
    Extract separator material information.
    
    Identifies separator type, material, thickness, porosity,
    and manufacturer.
    
    Args:
        request: ExtractSeparatorRequest with text
        
    Returns:
        Dictionary with separator data
    """
    try:
        if not request.text or len(request.text.strip()) == 0:
            raise HTTPException(
                status_code=400,
                detail="Text cannot be empty"
            )

        separator = parser.extract_separator_material(request.text)

        return {
            "success": True,
            "data": separator.to_dict(),
        }

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Error extracting separator: {str(e)}"
        )


@router.get("/health", response_model=HealthCheckResponse)
async def health_check():
    """
    Health check endpoint.
    
    Returns service status and readiness information.
    
    Returns:
        HealthCheckResponse with status information
    """
    return HealthCheckResponse(
        status="healthy",
        version="1.0.0",
        ready=True,
    )


# ============================================================================
# SUMMARY STATISTICS
# ============================================================================

"""
Phase 2.5 - Battery Structure Parser API
Total Endpoints: 6 (plus 1 health check)
- parse-battery-structure: Full parsing with all extractors
- extract-cell-config: Cell type and basic configuration
- extract-test-conditions: Temperature, voltage, rate, protocols
- extract-electrodes: Cathode, anode, thickness, loading
- extract-separator: Separator type, thickness, porosity
- health: Service status check

All endpoints follow FastAPI best practices:
✓ Type hints with Pydantic models
✓ Comprehensive error handling
✓ Clear documentation
✓ Consistent response format
✓ Input validation
✓ Async/await support

Integration: Works seamlessly with Phase 2.4 (Material Identifier)
and other Phase 2 tools through unified API structure.
"""
