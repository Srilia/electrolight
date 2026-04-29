"""
Phase 3.4 数据提取管道 (Data Extraction Pipeline)

功能: 从搜索结果中提取电池材料相关的关键数据
包括: 材料体系、性能指标、实验条件等

作者: Copilot
日期: 2026-04-18
"""

import logging
import re
from dataclasses import dataclass, field, asdict
from typing import List, Dict, Optional, Tuple, Any
from enum import Enum
from datetime import datetime

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


# ==================== 数据类 ====================

class MaterialCategory(Enum):
    """材料分类"""
    ELECTROLYTE = "electrolyte"              # 电解质
    CATHODE = "cathode"                      # 正极
    ANODE = "anode"                          # 负极
    SEPARATOR = "separator"                  # 隔膜
    BINDER = "binder"                        # 粘结剂
    ADDITIVE = "additive"                    # 添加剂
    SOLID_STATE = "solid_state"             # 固态材料
    OTHER = "other"                          # 其他


class PerformanceMetric(Enum):
    """性能指标类型"""
    CYCLE_LIFE = "cycle_life"               # 循环寿命
    IONIC_CONDUCTIVITY = "ionic_conductivity"  # 离子电导率
    COULOMBIC_EFFICIENCY = "coulombic_efficiency"  # 库伦效率
    CAPACITY_RETENTION = "capacity_retention"  # 容量保留率
    VOLTAGE_WINDOW = "voltage_window"      # 电压窗口
    INTERFACE_RESISTANCE = "interface_resistance"  # 界面阻抗
    TRANSFERENCE_NUMBER = "transference_number"  # 锂离子迁移数
    SPECIFIC_CAPACITY = "specific_capacity"  # 比容量
    ENERGY_DENSITY = "energy_density"      # 能量密度


@dataclass
class MaterialSystem:
    """材料体系"""
    category: MaterialCategory        # 材料分类
    composition: str                  # 组成成分
    purity: Optional[str] = None     # 纯度
    preparation_method: Optional[str] = None  # 制备方法
    structure: Optional[str] = None  # 晶体结构
    particle_size: Optional[str] = None  # 粒径
    metadata: Dict = field(default_factory=dict)
    
    def to_dict(self) -> Dict:
        """转换为字典"""
        return asdict(self)


@dataclass
class PerformanceData:
    """性能数据"""
    metric_type: PerformanceMetric   # 指标类型
    value: float                      # 数值
    unit: str                         # 单位
    condition: Optional[str] = None  # 测试条件
    temperature: Optional[float] = None  # 温度 (°C)
    voltage_range: Optional[str] = None  # 电压范围
    cycle_number: Optional[int] = None  # 循环周期数
    current_density: Optional[float] = None  # 电流密度
    confidence: float = 1.0           # 置信度 (0-1)
    metadata: Dict = field(default_factory=dict)
    
    def to_dict(self) -> Dict:
        """转换为字典"""
        data = asdict(self)
        data['metric_type'] = self.metric_type.value
        return data


@dataclass
class CellConfiguration:
    """全电池配置"""
    cathode: str                      # 正极材料
    anode: str                        # 负极材料
    electrolyte: str                  # 电解质
    separator: Optional[str] = None  # 隔膜
    additives: List[str] = field(default_factory=list)  # 添加剂
    electrolyte_volume: Optional[str] = None  # 电解质体积比
    operating_temp: Optional[str] = None  # 工作温度范围
    metadata: Dict = field(default_factory=dict)
    
    def to_dict(self) -> Dict:
        """转换为字典"""
        return asdict(self)


@dataclass
class CycleData:
    """循环性能数据"""
    initial_capacity: float           # 初始容量
    final_capacity: Optional[float] = None  # 最终容量
    cycle_number: int = 0             # 循环次数
    capacity_retention: Optional[float] = None  # 容量保留率
    coulombic_efficiency: Optional[float] = None  # 库伦效率
    voltage_range: Optional[str] = None  # 电压范围
    current_rate: Optional[str] = None  # 倍率
    temperature: Optional[float] = None  # 温度
    metadata: Dict = field(default_factory=dict)
    
    def to_dict(self) -> Dict:
        """转换为字典"""
        return asdict(self)


@dataclass
class ExtractedData:
    """提取的数据总体"""
    chunk_id: str                     # 来源块 ID
    source_file: str                  # 来源文件
    page_num: int                     # 页码
    
    materials: List[MaterialSystem] = field(default_factory=list)  # 材料体系
    cell_config: Optional[CellConfiguration] = None  # 全电池配置
    performance_metrics: List[PerformanceData] = field(default_factory=list)  # 性能指标
    cycle_data: Optional[CycleData] = None  # 循环数据
    
    extracted_text: str = ""          # 提取的原始文本段
    confidence_score: float = 1.0     # 整体置信度
    extraction_method: str = "regex"  # 提取方法
    timestamp: str = ""               # 提取时间
    
    def to_dict(self) -> Dict:
        """转换为字典"""
        return {
            'chunk_id': self.chunk_id,
            'source_file': self.source_file,
            'page_num': self.page_num,
            'materials': [m.to_dict() for m in self.materials],
            'cell_config': self.cell_config.to_dict() if self.cell_config else None,
            'performance_metrics': [p.to_dict() for p in self.performance_metrics],
            'cycle_data': self.cycle_data.to_dict() if self.cycle_data else None,
            'extracted_text': self.extracted_text,
            'confidence_score': self.confidence_score,
            'extraction_method': self.extraction_method,
            'timestamp': self.timestamp
        }


@dataclass
class ExtractionResult:
    """提取结果"""
    success: bool
    chunk_id: str
    data: Optional[ExtractedData] = None
    error_message: str = ""
    processing_time: float = 0.0


# ==================== 数据提取器 ====================

class DataExtractor:
    """
    数据提取基类
    
    从文本中提取电池材料相关的关键数据
    """
    
    def __init__(self):
        self.pattern_dict = {}
        self._init_patterns()
    
    def _init_patterns(self):
        """初始化正则表达式模式"""
        pass
    
    def extract(self, text: str, chunk_id: str, metadata: Dict) -> ExtractionResult:
        """
        提取数据
        
        Args:
            text: 输入文本
            chunk_id: 块 ID
            metadata: 块元数据
            
        Returns:
            提取结果
        """
        raise NotImplementedError
    
    def extract_batch(self, texts: List[str], 
                     chunk_ids: List[str],
                     metadatas: List[Dict]) -> List[ExtractionResult]:
        """批量提取"""
        results = []
        for text, cid, meta in zip(texts, chunk_ids, metadatas):
            result = self.extract(text, cid, meta)
            results.append(result)
        return results


# ==================== 正则表达式提取器 ====================

class RegexDataExtractor(DataExtractor):
    """
    基于正则表达式的数据提取器
    
    使用预定义的正则模式提取关键数据
    """
    
    def __init__(self):
        super().__init__()
    
    def _init_patterns(self):
        """初始化正则模式"""
        self.patterns = {
            # 性能指标模式
            'ionic_conductivity': [
                r'ionic\s+conductivity\s+(?:is\s+)?([0-9.]+)\s*S\s*/?\s*cm',
                r'ionic\s+conductivity[:\s]*([0-9.]+)',
                r'conductivity[:\s]*([0-9.]+)\s*S',
                r'σ\s*[=:]\s*([0-9.]+)',
            ],
            'coulombic_efficiency': [
                r'coulombic\s+efficiency\s+(?:is\s+)?([0-9.]+)\s*%',
                r'coulombic\s+efficiency[:\s]*([0-9.]+)',
                r'CE[:\s]*([0-9.]+)\s*%',
                r'库伦效率[:\s]*([0-9.]+)',
            ],
            'cycle_life': [
                r'(\d{3,})\s+cycles?',
                r'cycle[s]?\s+(?:life|performance)[:\s]*([0-9,]+)',
                r'循环[:\s]*([0-9,]+)',
            ],
            'capacity_retention': [
                r'capacity\s+retention\s+(?:is\s+)?([0-9.]+)\s*%',
                r'capacity\s+retention[:\s]*([0-9.]+)',
                r'容量保留[:\s]*([0-9.]+)',
            ],
            'voltage_window': [
                r'voltage\s+(?:window|range)[:\s]*([0-9.]+)\s*-\s*([0-9.]+)',
                r'([0-9.]+)\s*-\s*([0-9.]+)\s*V',
                r'电压[:\s]*([0-9.]+)\s*-\s*([0-9.]+)',
            ],
            'interface_resistance': [
                r'interface\s+resistance[:\s]*([0-9.]+)',
                r'Rct[:\s]*([0-9.]+)',
                r'界面阻抗[:\s]*([0-9.]+)',
            ],
            'transference_number': [
                r'transference\s+number[:\s]*([0-9.]+)',
                r'迁移数[:\s]*([0-9.]+)',
                r't\+[:\s]*([0-9.]+)',
            ]
        }
    
    def extract_ionic_conductivity(self, text: str) -> List[PerformanceData]:
        """提取离子电导率"""
        results = []
        for pattern in self.patterns['ionic_conductivity']:
            matches = re.finditer(pattern, text, re.IGNORECASE)
            for match in matches:
                try:
                    value = float(match.group(1))
                    result = PerformanceData(
                        metric_type=PerformanceMetric.IONIC_CONDUCTIVITY,
                        value=value,
                        unit='S/cm',
                        confidence=0.9
                    )
                    results.append(result)
                except (ValueError, IndexError):
                    continue
        return results
    
    def extract_coulombic_efficiency(self, text: str) -> List[PerformanceData]:
        """提取库伦效率"""
        results = []
        for pattern in self.patterns['coulombic_efficiency']:
            matches = re.finditer(pattern, text, re.IGNORECASE)
            for match in matches:
                try:
                    value = float(match.group(1))
                    if 0 <= value <= 100:  # 效率应该在 0-100% 范围
                        result = PerformanceData(
                            metric_type=PerformanceMetric.COULOMBIC_EFFICIENCY,
                            value=value,
                            unit='%',
                            confidence=0.9
                        )
                        results.append(result)
                except (ValueError, IndexError):
                    continue
        return results
    
    def extract_cycle_life(self, text: str) -> List[PerformanceData]:
        """提取循环寿命"""
        results = []
        for pattern in self.patterns['cycle_life']:
            matches = re.finditer(pattern, text, re.IGNORECASE)
            for match in matches:
                try:
                    value_str = match.group(1).replace(',', '')
                    value = float(value_str)
                    if value > 0:  # 循环数应该为正数
                        result = PerformanceData(
                            metric_type=PerformanceMetric.CYCLE_LIFE,
                            value=value,
                            unit='cycles',
                            confidence=0.85
                        )
                        results.append(result)
                except (ValueError, IndexError):
                    continue
        return results
    
    def extract_voltage_window(self, text: str) -> List[PerformanceData]:
        """提取电压窗口"""
        results = []
        for pattern in self.patterns['voltage_window']:
            matches = re.finditer(pattern, text, re.IGNORECASE)
            for match in matches:
                try:
                    if len(match.groups()) >= 2:
                        v_min = float(match.group(1))
                        v_max = float(match.group(2))
                        if 0 <= v_min < v_max <= 10:  # 合理的电压范围
                            result = PerformanceData(
                                metric_type=PerformanceMetric.VOLTAGE_WINDOW,
                                value=v_max - v_min,
                                unit='V',
                                voltage_range=f"{v_min}-{v_max}",
                                confidence=0.9
                            )
                            results.append(result)
                except (ValueError, IndexError):
                    continue
        return results
    
    def extract(self, text: str, chunk_id: str, metadata: Dict) -> ExtractionResult:
        """
        提取数据
        
        Args:
            text: 输入文本
            chunk_id: 块 ID
            metadata: 块元数据
            
        Returns:
            提取结果
        """
        import time
        start_time = time.time()
        
        try:
            extracted_data = ExtractedData(
                chunk_id=chunk_id,
                source_file=metadata.get('source_file', ''),
                page_num=metadata.get('page_num', 0),
                extracted_text=text[:200] + '...' if len(text) > 200 else text,
                timestamp=datetime.now().isoformat()
            )
            
            # 提取各类性能指标
            performance_metrics = []
            performance_metrics.extend(self.extract_ionic_conductivity(text))
            performance_metrics.extend(self.extract_coulombic_efficiency(text))
            performance_metrics.extend(self.extract_cycle_life(text))
            performance_metrics.extend(self.extract_voltage_window(text))
            
            extracted_data.performance_metrics = performance_metrics
            
            # 计算置信度
            if performance_metrics:
                avg_confidence = sum(m.confidence for m in performance_metrics) / len(performance_metrics)
                extracted_data.confidence_score = avg_confidence
            
            processing_time = time.time() - start_time
            
            return ExtractionResult(
                success=len(performance_metrics) > 0,
                chunk_id=chunk_id,
                data=extracted_data,
                processing_time=processing_time
            )
        
        except Exception as e:
            processing_time = time.time() - start_time
            return ExtractionResult(
                success=False,
                chunk_id=chunk_id,
                error_message=str(e),
                processing_time=processing_time
            )


# ==================== 数据提取管道 ====================

class DataExtractionPipeline:
    """
    完整的数据提取管道
    
    接收搜索结果或文本块，提取关键数据
    """
    
    def __init__(self, extractor_type: str = "regex"):
        """
        初始化管道
        
        Args:
            extractor_type: 提取器类型 ('regex', 'ml', 'hybrid')
        """
        if extractor_type == "regex":
            self.extractor = RegexDataExtractor()
        else:
            logger.warning(f"不支持的提取器类型: {extractor_type}，使用 regex")
            self.extractor = RegexDataExtractor()
        
        self.results: List[ExtractionResult] = []
        logger.info(f"初始化数据提取管道，提取器: {extractor_type}")
    
    def extract_from_text(self, text: str, chunk_id: str, metadata: Dict) -> ExtractionResult:
        """
        从文本提取数据
        
        Args:
            text: 输入文本
            chunk_id: 块 ID
            metadata: 块元数据
            
        Returns:
            提取结果
        """
        result = self.extractor.extract(text, chunk_id, metadata)
        self.results.append(result)
        return result
    
    def extract_from_chunks(self, chunks: List) -> List[ExtractionResult]:
        """
        从文本块提取数据
        
        Args:
            chunks: TextChunk 对象列表
            
        Returns:
            提取结果列表
        """
        results = []
        for i, chunk in enumerate(chunks):
            metadata = {
                'source_file': chunk.source_file,
                'page_num': chunk.page_num,
                'chunk_type': chunk.chunk_type
            }
            result = self.extract_from_text(chunk.text, chunk.chunk_id, metadata)
            results.append(result)
            
            if (i + 1) % 10 == 0:
                logger.info(f"已处理 {i+1}/{len(chunks)} 个块")
        
        logger.info(f"完成提取: {len(results)} 个块")
        return results
    
    def extract_from_search_results(self, search_results: List) -> List[ExtractionResult]:
        """
        从搜索结果提取数据
        
        Args:
            search_results: SearchResult 对象列表 (来自 Phase 3.3)
            
        Returns:
            提取结果列表
        """
        results = []
        for result in search_results:
            metadata = {
                'source_file': result.metadata.get('source_file', ''),
                'page_num': result.page_num,
                'similarity': result.similarity
            }
            # 使用预览文本或完整文本
            text = result.text_preview if result.text_preview else result.chunk_id
            extraction_result = self.extract_from_text(text, result.chunk_id, metadata)
            results.append(extraction_result)
        
        logger.info(f"从搜索结果提取数据: {len(results)} 个结果")
        return results
    
    def get_stats(self) -> Dict:
        """获取统计信息"""
        success_count = sum(1 for r in self.results if r.success)
        total_metrics = sum(len(r.data.performance_metrics) 
                          if r.data else 0 for r in self.results)
        
        return {
            'total_processed': len(self.results),
            'successful': success_count,
            'failed': len(self.results) - success_count,
            'total_metrics_extracted': total_metrics,
            'average_confidence': sum(r.data.confidence_score 
                                     if r.data else 0 for r in self.results) / max(1, len(self.results))
        }
    
    def get_extracted_data(self) -> List[ExtractedData]:
        """获取所有提取的数据"""
        return [r.data for r in self.results if r.success and r.data]


# ==================== 工具函数 ====================

def filter_by_confidence(results: List[ExtractedData], 
                        min_confidence: float = 0.8) -> List[ExtractedData]:
    """
    按置信度过滤结果
    
    Args:
        results: 提取结果列表
        min_confidence: 最小置信度
        
    Returns:
        过滤后的结果
    """
    return [r for r in results if r.confidence_score >= min_confidence]


def merge_materials(materials: List[MaterialSystem]) -> Dict[str, int]:
    """
    合并材料体系统计
    
    Args:
        materials: 材料列表
        
    Returns:
        材料分类统计
    """
    stats = {}
    for material in materials:
        key = f"{material.category.value}:{material.composition}"
        stats[key] = stats.get(key, 0) + 1
    return stats


def aggregate_metrics(results: List[ExtractedData]) -> Dict[str, List[float]]:
    """
    聚合性能指标
    
    Args:
        results: 提取结果列表
        
    Returns:
        按指标类型聚合的数值列表
    """
    aggregated = {}
    for result in results:
        for metric in result.performance_metrics:
            key = metric.metric_type.value
            if key not in aggregated:
                aggregated[key] = []
            aggregated[key].append(metric.value)
    return aggregated


if __name__ == "__main__":
    # 演示
    print("=== 数据提取系统演示 ===\n")
    
    # 创建管道
    pipeline = DataExtractionPipeline(extractor_type="regex")
    
    # 示例文本
    sample_text = """
    The ionic conductivity of the electrolyte is 1.5 S/cm at room temperature.
    The coulombic efficiency is 98.5% over 100 cycles.
    The voltage window is 0.5-4.5 V.
    After 500 cycles, the capacity retention is 95%.
    """
    
    # 提取
    print("提取示例文本...")
    result = pipeline.extract_from_text(
        sample_text,
        chunk_id="demo_chunk_1",
        metadata={'source_file': 'example.pdf', 'page_num': 1}
    )
    
    if result.success and result.data:
        print(f"成功提取 {len(result.data.performance_metrics)} 个指标:")
        for metric in result.data.performance_metrics:
            print(f"  - {metric.metric_type.value}: {metric.value} {metric.unit}")
    else:
        print(f"提取失败: {result.error_message}")
    
    # 统计
    print("\n统计信息:")
    stats = pipeline.get_stats()
    for key, value in stats.items():
        print(f"  {key}: {value}")
