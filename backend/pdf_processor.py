"""
PDF 处理器 (Phase 3.1)

负责 PDF 文件的解析、文本提取、图片提取、元数据提取等功能。

主要功能:
1. PDF 文本提取 - 使用 pdfplumber/PyPDF2
2. 图片提取 - 使用 pdf2image/PyMuPDF
3. 元数据提取 - 标题、作者、日期、页数
4. 参考文献提取 - 从文本中识别参考文献
5. 章节和段落分割 - 结构化文本
6. 质量检查 - 验证提取的数据

使用示例:
    processor = PDFProcessor()
    result = processor.process_pdf("/path/to/paper.pdf")
    
    # 访问提取的信息
    print(result.text)           # 完整文本
    print(result.metadata)       # 元数据
    print(result.images)         # 提取的图片
    print(result.citations)      # 参考文献
    print(result.confidence)     # 置信度
"""

import os
import re
import logging
from pathlib import Path
from typing import Optional, List, Dict, Tuple, Any
from dataclasses import dataclass, field, asdict
from datetime import datetime

try:
    import pdfplumber
    PDFPLUMBER_AVAILABLE = True
except ImportError:
    PDFPLUMBER_AVAILABLE = False

try:
    from PyPDF2 import PdfReader
    PYPDF2_AVAILABLE = True
except ImportError:
    PYPDF2_AVAILABLE = False

try:
    from pdf2image import convert_from_path
    PDF2IMAGE_AVAILABLE = True
except ImportError:
    PDF2IMAGE_AVAILABLE = False

try:
    import fitz  # PyMuPDF
    PYMUPDF_AVAILABLE = True
except ImportError:
    PYMUPDF_AVAILABLE = False

# 配置日志
logger = logging.getLogger(__name__)


# ==================== 数据类 ====================

@dataclass
class PDFMetadata:
    """PDF 元数据"""
    title: Optional[str] = None
    author: Optional[str] = None
    subject: Optional[str] = None
    creation_date: Optional[str] = None
    modification_date: Optional[str] = None
    creator: Optional[str] = None
    producer: Optional[str] = None
    page_count: int = 0
    file_size_mb: float = 0.0
    encryption: bool = False


@dataclass
class PDFPage:
    """PDF 页面信息"""
    page_num: int
    text: str
    page_height: float
    page_width: float
    image_count: int = 0
    table_count: int = 0


@dataclass
class Citation:
    """引用信息"""
    text: str
    page_num: int
    position: str  # 位置描述，如"页脚", "参考文献"
    confidence: float = 0.8


@dataclass
class PDFProcessingResult:
    """PDF 处理结果"""
    # 基本信息
    file_path: str
    processing_time: float = 0.0
    
    # 提取的文本
    full_text: str = ""
    pages: List[PDFPage] = field(default_factory=list)
    
    # 元数据
    metadata: PDFMetadata = field(default_factory=PDFMetadata)
    
    # 结构信息
    chapters: List[str] = field(default_factory=list)
    paragraphs: List[str] = field(default_factory=list)
    
    # 引用和参考
    citations: List[Citation] = field(default_factory=list)
    references: List[str] = field(default_factory=list)
    
    # 图片信息
    image_count: int = 0
    image_paths: List[str] = field(default_factory=list)
    
    # 质量指标
    confidence: float = 0.0
    errors: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    
    def to_dict(self) -> dict:
        """转换为字典"""
        result = asdict(self)
        result['pages'] = [asdict(p) for p in self.pages]
        result['metadata'] = asdict(self.metadata)
        result['citations'] = [asdict(c) for c in self.citations]
        return result
    
    def is_valid(self) -> bool:
        """检查结果是否有效"""
        return (
            len(self.full_text) > 100 and  # 至少有 100 个字符
            len(self.errors) == 0 and      # 没有致命错误
            self.confidence > 0.5          # 置信度大于 50%
        )


# ==================== PDF 处理器 ====================

class PDFProcessor:
    """PDF 处理器
    
    主要功能:
    - 文本提取
    - 图片提取
    - 元数据提取
    - 参考文献提取
    - 章节分割
    - 质量检查
    """
    
    # 正则表达式模式
    REFERENCE_PATTERN = re.compile(
        r'\[\d+\]|\(\d{4}\)|ref\.|reference|citation',
        re.IGNORECASE
    )
    
    CHAPTER_PATTERN = re.compile(
        r'^(Chapter|Section|Part|\d+\.)\s+',
        re.MULTILINE
    )
    
    PARAGRAPH_SPLIT_PATTERN = re.compile(r'\n\s*\n+')
    
    def __init__(self, 
                 use_pdfplumber: bool = True,
                 extract_images: bool = True,
                 extract_citations: bool = True,
                 max_pages: Optional[int] = None):
        """
        初始化 PDF 处理器
        
        Args:
            use_pdfplumber: 是否优先使用 pdfplumber
            extract_images: 是否提取图片
            extract_citations: 是否提取引用信息
            max_pages: 最多处理的页数
        """
        self.use_pdfplumber = use_pdfplumber and PDFPLUMBER_AVAILABLE
        self.extract_images = extract_images
        self.extract_citations = extract_citations
        self.max_pages = max_pages
        
        # 检查依赖
        if not (PDFPLUMBER_AVAILABLE or PYPDF2_AVAILABLE):
            raise ImportError("需要安装 pdfplumber 或 PyPDF2")
    
    def process_pdf(self, file_path: str) -> PDFProcessingResult:
        """
        处理 PDF 文件
        
        Args:
            file_path: PDF 文件路径
            
        Returns:
            PDFProcessingResult: 处理结果
        """
        import time
        start_time = time.time()
        
        result = PDFProcessingResult(file_path=file_path)
        
        try:
            # 验证文件
            if not self._validate_pdf(file_path):
                result.errors.append(f"Invalid PDF file: {file_path}")
                return result
            
            # 提取元数据和文本
            if self.use_pdfplumber:
                self._process_with_pdfplumber(file_path, result)
            else:
                self._process_with_pypdf2(file_path, result)
            
            # 提取图片
            if self.extract_images:
                self._extract_images(file_path, result)
            
            # 处理文本
            self._process_text(result)
            
            # 提取引用
            if self.extract_citations:
                self._extract_citations(result)
            
            # 计算置信度
            self._calculate_confidence(result)
            
            result.processing_time = time.time() - start_time
            
        except Exception as e:
            logger.error(f"Error processing PDF {file_path}: {str(e)}")
            result.errors.append(str(e))
            result.confidence = 0.0
        
        return result
    
    def _validate_pdf(self, file_path: str) -> bool:
        """验证 PDF 文件"""
        if not os.path.exists(file_path):
            return False
        
        if not file_path.lower().endswith('.pdf'):
            return False
        
        if os.path.getsize(file_path) == 0:
            return False
        
        return True
    
    def _process_with_pdfplumber(self, file_path: str, result: PDFProcessingResult) -> None:
        """使用 pdfplumber 处理 PDF"""
        try:
            with pdfplumber.open(file_path) as pdf:
                # 提取元数据
                self._extract_metadata_pdfplumber(pdf, result)
                
                # 提取文本
                full_text_parts = []
                pages_to_process = min(len(pdf.pages), self.max_pages or len(pdf.pages))
                
                for page_num, page in enumerate(pdf.pages[:pages_to_process]):
                    text = page.extract_text() or ""
                    full_text_parts.append(text)
                    
                    # 创建页面对象
                    pdf_page = PDFPage(
                        page_num=page_num + 1,
                        text=text,
                        page_width=page.width,
                        page_height=page.height
                    )
                    result.pages.append(pdf_page)
                
                result.full_text = "\n\n".join(full_text_parts)
                
        except Exception as e:
            logger.warning(f"Error with pdfplumber: {str(e)}, falling back to PyPDF2")
            if PYPDF2_AVAILABLE:
                self._process_with_pypdf2(file_path, result)
            else:
                raise
    
    def _process_with_pypdf2(self, file_path: str, result: PDFProcessingResult) -> None:
        """使用 PyPDF2 处理 PDF"""
        try:
            with open(file_path, 'rb') as f:
                pdf_reader = PdfReader(f)
                
                # 提取元数据
                self._extract_metadata_pypdf2(pdf_reader, result)
                
                # 提取文本
                full_text_parts = []
                pages_to_process = min(len(pdf_reader.pages), self.max_pages or len(pdf_reader.pages))
                
                for page_num, page in enumerate(pdf_reader.pages[:pages_to_process]):
                    text = page.extract_text() or ""
                    full_text_parts.append(text)
                    
                    # 创建页面对象
                    pdf_page = PDFPage(
                        page_num=page_num + 1,
                        text=text,
                        page_width=float(page.mediabox.width),
                        page_height=float(page.mediabox.height)
                    )
                    result.pages.append(pdf_page)
                
                result.full_text = "\n\n".join(full_text_parts)
                
        except Exception as e:
            logger.error(f"Error with PyPDF2: {str(e)}")
            raise
    
    def _extract_metadata_pdfplumber(self, pdf, result: PDFProcessingResult) -> None:
        """从 pdfplumber 提取元数据"""
        if pdf.metadata:
            result.metadata.title = pdf.metadata.get('Title')
            result.metadata.author = pdf.metadata.get('Author')
            result.metadata.subject = pdf.metadata.get('Subject')
            result.metadata.creator = pdf.metadata.get('Creator')
            result.metadata.producer = pdf.metadata.get('Producer')
            result.metadata.creation_date = str(pdf.metadata.get('CreationDate', ''))
            result.metadata.modification_date = str(pdf.metadata.get('ModDate', ''))
            result.metadata.encryption = pdf.is_encrypted
        
        result.metadata.page_count = len(pdf.pages)
        result.metadata.file_size_mb = os.path.getsize(pdf.filename) / (1024 * 1024)
    
    def _extract_metadata_pypdf2(self, pdf_reader, result: PDFProcessingResult) -> None:
        """从 PyPDF2 提取元数据"""
        if pdf_reader.metadata:
            result.metadata.title = pdf_reader.metadata.get('/Title')
            result.metadata.author = pdf_reader.metadata.get('/Author')
            result.metadata.subject = pdf_reader.metadata.get('/Subject')
            result.metadata.creator = pdf_reader.metadata.get('/Creator')
            result.metadata.producer = pdf_reader.metadata.get('/Producer')
            result.metadata.encryption = pdf_reader.is_encrypted
        
        result.metadata.page_count = len(pdf_reader.pages)
    
    def _process_text(self, result: PDFProcessingResult) -> None:
        """处理提取的文本"""
        # 分割章节
        self._split_chapters(result)
        
        # 分割段落
        self._split_paragraphs(result)
        
        # 清理文本
        result.full_text = self._clean_text(result.full_text)
    
    def _split_chapters(self, result: PDFProcessingResult) -> None:
        """分割章节"""
        chapters = self.CHAPTER_PATTERN.split(result.full_text)
        result.chapters = [ch.strip() for ch in chapters if ch.strip()]
    
    def _split_paragraphs(self, result: PDFProcessingResult) -> None:
        """分割段落"""
        paragraphs = self.PARAGRAPH_SPLIT_PATTERN.split(result.full_text)
        result.paragraphs = [p.strip() for p in paragraphs if len(p.strip()) > 50]
    
    def _extract_images(self, file_path: str, result: PDFProcessingResult) -> None:
        """提取图片"""
        try:
            if PYMUPDF_AVAILABLE:
                self._extract_images_pymupdf(file_path, result)
            elif PDF2IMAGE_AVAILABLE:
                self._extract_images_pdf2image(file_path, result)
        except Exception as e:
            logger.warning(f"Error extracting images: {str(e)}")
            result.warnings.append(f"Image extraction failed: {str(e)}")
    
    def _extract_images_pymupdf(self, file_path: str, result: PDFProcessingResult) -> None:
        """使用 PyMuPDF 提取图片"""
        doc = fitz.open(file_path)
        output_dir = Path(file_path).parent / "extracted_images"
        output_dir.mkdir(exist_ok=True)
        
        image_count = 0
        for page_num, page in enumerate(doc):
            images = page.get_images()
            for img_index, img_id in enumerate(images):
                xref = img_id[0]
                pix = fitz.Pixmap(doc, xref)
                
                img_path = output_dir / f"page_{page_num+1}_image_{img_index+1}.png"
                pix.save(str(img_path))
                result.image_paths.append(str(img_path))
                image_count += 1
        
        result.image_count = image_count
        logger.info(f"Extracted {image_count} images from {file_path}")
    
    def _extract_images_pdf2image(self, file_path: str, result: PDFProcessingResult) -> None:
        """使用 pdf2image 提取图片"""
        output_dir = Path(file_path).parent / "extracted_images"
        output_dir.mkdir(exist_ok=True)
        
        pages_to_process = self.max_pages or 999
        images = convert_from_path(file_path, last_page=pages_to_process)
        
        for page_num, image in enumerate(images):
            img_path = output_dir / f"page_{page_num+1}.jpg"
            image.save(str(img_path), 'JPEG')
            result.image_paths.append(str(img_path))
        
        result.image_count = len(images)
        logger.info(f"Extracted {len(images)} images from {file_path}")
    
    def _extract_citations(self, result: PDFProcessingResult) -> None:
        """提取引用信息"""
        for page_num, page in enumerate(result.pages, 1):
            # 查找引用标记
            matches = self.REFERENCE_PATTERN.finditer(page.text)
            for match in matches:
                citation = Citation(
                    text=match.group(),
                    page_num=page_num,
                    position="text",
                    confidence=0.7
                )
                result.citations.append(citation)
        
        # 提取参考文献部分
        self._extract_references(result)
    
    def _extract_references(self, result: PDFProcessingResult) -> None:
        """提取参考文献列表"""
        ref_patterns = [
            r'(?:References?|Bibliography|References?|Cited Works).*?(?:\Z|\n\n)',
            r'\[[\d\]]+.*?(?:\Z|\n)'
        ]
        
        for pattern in ref_patterns:
            matches = re.finditer(pattern, result.full_text, re.IGNORECASE | re.DOTALL)
            for match in matches:
                refs = match.group().strip().split('\n')
                result.references.extend([r.strip() for r in refs if r.strip()])
    
    def _clean_text(self, text: str) -> str:
        """清理文本"""
        # 移除多余的空白
        text = re.sub(r'\n\s*\n+', '\n\n', text)
        text = re.sub(r' +', ' ', text)
        
        # 移除特殊字符但保留重要的标点
        # text = re.sub(r'[^\w\s\.\,\-\:\;\(\)\[\]]', '', text)
        
        return text.strip()
    
    def _calculate_confidence(self, result: PDFProcessingResult) -> None:
        """计算置信度"""
        score = 1.0
        
        # 检查文本长度
        if len(result.full_text) < 100:
            score -= 0.3
        elif len(result.full_text) < 1000:
            score -= 0.1
        
        # 检查元数据
        if not result.metadata.title:
            score -= 0.1
        if not result.metadata.author:
            score -= 0.05
        
        # 检查页面数
        if result.metadata.page_count == 0:
            score -= 0.2
        
        # 检查错误
        if result.errors:
            score -= 0.2 * len(result.errors)
        
        # 检查警告
        if result.warnings:
            score -= 0.05 * len(result.warnings)
        
        result.confidence = max(0.0, min(1.0, score))


# ==================== 工具函数 ====================

def extract_pdf_text(file_path: str) -> str:
    """快速提取 PDF 文本"""
    processor = PDFProcessor()
    result = processor.process_pdf(file_path)
    return result.full_text


def extract_pdf_metadata(file_path: str) -> Dict[str, Any]:
    """快速提取 PDF 元数据"""
    processor = PDFProcessor()
    result = processor.process_pdf(file_path)
    return asdict(result.metadata)


if __name__ == "__main__":
    # 测试代码
    import sys
    
    if len(sys.argv) > 1:
        pdf_path = sys.argv[1]
        processor = PDFProcessor()
        result = processor.process_pdf(pdf_path)
        
        print(f"File: {result.file_path}")
        print(f"Title: {result.metadata.title}")
        print(f"Author: {result.metadata.author}")
        print(f"Pages: {result.metadata.page_count}")
        print(f"Text length: {len(result.full_text)} characters")
        print(f"Confidence: {result.confidence:.0%}")
        print(f"Processing time: {result.processing_time:.2f}s")
