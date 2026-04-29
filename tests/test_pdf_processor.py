"""
PDF 处理器单元测试 (Phase 3.1)

覆盖以下功能:
- PDF 元数据提取
- 文本提取
- 图片提取（模拟）
- 引用信息提取
- 结果数据类
- 错误处理
"""

import pytest
import os
import tempfile
from pathlib import Path
from dataclasses import asdict

# 模拟 PDF 库（如果不可用）
try:
    import pdfplumber
    HAS_PDFPLUMBER = True
except ImportError:
    HAS_PDFPLUMBER = False

try:
    from PyPDF2 import PdfReader
    HAS_PYPDF2 = True
except ImportError:
    HAS_PYPDF2 = False

from backend.pdf_processor import (
    PDFProcessor,
    PDFMetadata,
    PDFPage,
    Citation,
    PDFProcessingResult,
    extract_pdf_text,
    extract_pdf_metadata
)


# ==================== 测试数据和工具 ====================

@pytest.fixture
def temp_pdf_file():
    """创建临时 PDF 文件用于测试"""
    # 创建一个简单的 PDF 文件（如果可能）
    with tempfile.NamedTemporaryFile(suffix='.pdf', delete=False) as f:
        # 这里我们创建一个最小的 PDF 文件
        pdf_content = b"""%PDF-1.4
1 0 obj
<< /Type /Catalog /Pages 2 0 R >>
endobj
2 0 obj
<< /Type /Pages /Kids [3 0 R] /Count 1 >>
endobj
3 0 obj
<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << >> >>
endobj
4 0 obj
<< >>
stream
BT
/F1 12 Tf
100 700 Td
(Test PDF Document) Tj
ET
endstream
endobj
xref
0 5
0000000000 65535 f 
0000000009 00000 n 
0000000058 00000 n 
0000000115 00000 n 
0000000214 00000 n 
trailer
<< /Size 5 /Root 1 0 R >>
startxref
300
%%EOF"""
        f.write(pdf_content)
        temp_path = f.name
    
    yield temp_path
    
    # 清理
    if os.path.exists(temp_path):
        os.unlink(temp_path)


# ==================== 数据类测试 ====================

class TestPDFMetadata:
    """PDFMetadata 数据类测试"""
    
    def test_metadata_creation(self):
        """测试元数据创建"""
        meta = PDFMetadata(
            title="Test Paper",
            author="John Doe",
            page_count=10
        )
        assert meta.title == "Test Paper"
        assert meta.author == "John Doe"
        assert meta.page_count == 10
    
    def test_metadata_defaults(self):
        """测试元数据默认值"""
        meta = PDFMetadata()
        assert meta.title is None
        assert meta.author is None
        assert meta.page_count == 0
        assert meta.file_size_mb == 0.0
        assert meta.encryption is False
    
    def test_metadata_to_dict(self):
        """测试元数据转为字典"""
        meta = PDFMetadata(title="Test", author="Author", page_count=5)
        meta_dict = asdict(meta)
        assert meta_dict['title'] == "Test"
        assert meta_dict['page_count'] == 5


class TestPDFPage:
    """PDFPage 数据类测试"""
    
    def test_page_creation(self):
        """测试页面创建"""
        page = PDFPage(
            page_num=1,
            text="This is page 1",
            page_height=792,
            page_width=612
        )
        assert page.page_num == 1
        assert page.text == "This is page 1"
        assert page.page_height == 792
    
    def test_page_defaults(self):
        """测试页面默认值"""
        page = PDFPage(page_num=1, text="", page_height=0, page_width=0)
        assert page.image_count == 0
        assert page.table_count == 0


class TestCitation:
    """Citation 数据类测试"""
    
    def test_citation_creation(self):
        """测试引用创建"""
        citation = Citation(
            text="[1]",
            page_num=5,
            position="text",
            confidence=0.9
        )
        assert citation.text == "[1]"
        assert citation.page_num == 5
        assert citation.confidence == 0.9
    
    def test_citation_defaults(self):
        """测试引用默认置信度"""
        citation = Citation(text="[2]", page_num=6, position="footer")
        assert citation.confidence == 0.8


class TestPDFProcessingResult:
    """PDFProcessingResult 数据类测试"""
    
    def test_result_creation(self):
        """测试结果创建"""
        result = PDFProcessingResult(file_path="/path/to/file.pdf")
        assert result.file_path == "/path/to/file.pdf"
        assert result.full_text == ""
        assert result.confidence == 0.0
    
    def test_result_to_dict(self):
        """测试结果转为字典"""
        result = PDFProcessingResult(
            file_path="/path/to/file.pdf",
            full_text="Test content",
            confidence=0.85
        )
        result_dict = result.to_dict()
        assert result_dict['file_path'] == "/path/to/file.pdf"
        assert result_dict['full_text'] == "Test content"
        assert result_dict['confidence'] == 0.85
    
    def test_result_is_valid(self):
        """测试结果有效性检查"""
        # 无效：文本太短
        result = PDFProcessingResult(file_path="test.pdf", full_text="short")
        assert not result.is_valid()
        
        # 有效：足够的文本，无错误，足够的置信度
        result = PDFProcessingResult(
            file_path="test.pdf",
            full_text="a" * 200,
            confidence=0.8,
            errors=[]
        )
        assert result.is_valid()
        
        # 无效：有错误
        result = PDFProcessingResult(
            file_path="test.pdf",
            full_text="a" * 200,
            confidence=0.8,
            errors=["Some error"]
        )
        assert not result.is_valid()


# ==================== PDF 处理器测试 ====================

class TestPDFProcessor:
    """PDFProcessor 类测试"""
    
    def test_processor_initialization(self):
        """测试处理器初始化"""
        processor = PDFProcessor()
        assert processor.max_pages is None
        assert processor.extract_images is True
        assert processor.extract_citations is True
    
    def test_processor_initialization_with_params(self):
        """测试带参数的初始化"""
        processor = PDFProcessor(
            max_pages=10,
            extract_images=False,
            extract_citations=False
        )
        assert processor.max_pages == 10
        assert processor.extract_images is False
        assert processor.extract_citations is False
    
    def test_validate_pdf_invalid_file(self):
        """测试 PDF 验证 - 无效文件"""
        processor = PDFProcessor()
        assert not processor._validate_pdf("/nonexistent/file.pdf")
        assert not processor._validate_pdf("/path/to/file.txt")
    
    def test_clean_text(self):
        """测试文本清理"""
        processor = PDFProcessor()
        
        # 测试多余空白处理
        text = "This  is   a   test\n\n\nwith  spaces"
        cleaned = processor._clean_text(text)
        assert "  " not in cleaned  # 不应该有双空格
        assert "\n\n\n" not in cleaned  # 不应该有三个换行
    
    def test_split_paragraphs(self):
        """测试段落分割"""
        processor = PDFProcessor()
        result = PDFProcessingResult(
            file_path="test.pdf",
            full_text="""First paragraph with some content here.

Second paragraph here with content.

Third paragraph."""
        )
        processor._split_paragraphs(result)
        
        assert len(result.paragraphs) > 0
        assert any("First" in p for p in result.paragraphs)
    
    def test_calculate_confidence(self):
        """测试置信度计算"""
        processor = PDFProcessor()
        
        # 低置信度：文本少，无元数据
        result = PDFProcessingResult(
            file_path="test.pdf",
            full_text="short",
            metadata=PDFMetadata()
        )
        processor._calculate_confidence(result)
        assert result.confidence < 0.5
        
        # 高置信度：足够文本，有元数据
        result = PDFProcessingResult(
            file_path="test.pdf",
            full_text="a" * 5000,
            metadata=PDFMetadata(
                title="Test Paper",
                author="Author",
                page_count=10
            )
        )
        processor._calculate_confidence(result)
        assert result.confidence > 0.7
    
    def test_calculate_confidence_with_errors(self):
        """测试带错误的置信度计算"""
        processor = PDFProcessor()
        result = PDFProcessingResult(
            file_path="test.pdf",
            full_text="a" * 5000,
            confidence=1.0,
            errors=["Error 1", "Error 2"]
        )
        processor._calculate_confidence(result)
        
        # 置信度应该因错误而降低
        assert result.confidence < 1.0


# ==================== 文本处理测试 ====================

class TestTextProcessing:
    """文本处理功能测试"""
    
    def test_extract_references(self):
        """测试参考文献提取"""
        processor = PDFProcessor()
        result = PDFProcessingResult(
            file_path="test.pdf",
            full_text="""
Some text here.

References:
[1] Smith et al. (2020) Nature
[2] Johnson (2021) Science
[3] Brown et al. (2022) JACS
"""
        )
        processor._extract_references(result)
        
        # 应该提取了参考文献
        assert len(result.references) > 0
    
    def test_extract_citations(self):
        """测试引用提取"""
        processor = PDFProcessor(extract_citations=True)
        result = PDFProcessingResult(
            file_path="test.pdf",
            full_text="This is a citation [1] in the text.",
            pages=[
                PDFPage(
                    page_num=1,
                    text="This is a citation [1] in the text.",
                    page_width=612,
                    page_height=792
                )
            ]
        )
        processor._extract_citations(result)
        
        # 应该找到引用
        assert len(result.citations) > 0 or len(result.references) > 0


# ==================== 正则表达式测试 ====================

class TestRegexPatterns:
    """正则表达式测试"""
    
    def test_reference_pattern(self):
        """测试参考文献模式匹配"""
        pattern = PDFProcessor.REFERENCE_PATTERN
        
        assert pattern.search("[1]")
        assert pattern.search("(2020)")
        assert pattern.search("reference")
        assert pattern.search("Citation")
    
    def test_chapter_pattern(self):
        """测试章节模式匹配"""
        pattern = PDFProcessor.CHAPTER_PATTERN
        
        assert pattern.search("Chapter 1 Introduction")
        assert pattern.search("Section 2.1 Methods")
        assert pattern.search("1. Introduction")


# ==================== 工具函数测试 ====================

class TestToolFunctions:
    """工具函数测试"""
    
    def test_extract_pdf_text_nonexistent(self):
        """测试提取不存在的 PDF 文本"""
        # 应该不抛出异常，但返回空结果
        result = extract_pdf_text("/nonexistent/file.pdf")
        assert isinstance(result, str)
    
    def test_extract_pdf_metadata_nonexistent(self):
        """测试提取不存在的 PDF 元数据"""
        # 应该不抛出异常，但返回空结果
        result = extract_pdf_metadata("/nonexistent/file.pdf")
        assert isinstance(result, dict)


# ==================== 集成测试 ====================

@pytest.mark.skipif(
    not (HAS_PDFPLUMBER or HAS_PYPDF2),
    reason="需要安装 pdfplumber 或 PyPDF2"
)
class TestPDFProcessingIntegration:
    """PDF 处理集成测试"""
    
    def test_process_valid_pdf(self, temp_pdf_file):
        """测试处理有效的 PDF"""
        if not os.path.exists(temp_pdf_file):
            pytest.skip("无法创建临时 PDF 文件")
        
        processor = PDFProcessor(extract_images=False)
        result = processor.process_pdf(temp_pdf_file)
        
        assert result.file_path == temp_pdf_file
        assert result.processing_time >= 0
        assert len(result.errors) == 0 or result.confidence > 0
    
    def test_process_pdf_with_max_pages(self, temp_pdf_file):
        """测试带最大页数限制的处理"""
        if not os.path.exists(temp_pdf_file):
            pytest.skip("无法创建临时 PDF 文件")
        
        processor = PDFProcessor(max_pages=1, extract_images=False)
        result = processor.process_pdf(temp_pdf_file)
        
        assert result.metadata.page_count <= 1 or len(result.pages) <= 1


# ==================== 性能测试 ====================

class TestPerformance:
    """性能测试"""
    
    def test_text_cleaning_performance(self):
        """测试文本清理性能"""
        processor = PDFProcessor()
        
        # 生成大文本
        large_text = "word " * 100000
        
        import time
        start = time.time()
        cleaned = processor._clean_text(large_text)
        elapsed = time.time() - start
        
        # 应该在合理时间内完成
        assert elapsed < 5.0  # 5 秒
        assert len(cleaned) > 0
    
    def test_paragraph_splitting_performance(self):
        """测试段落分割性能"""
        processor = PDFProcessor()
        
        # 生成包含多个段落的文本
        text = "\n\n".join(["paragraph " * 50 for _ in range(100)])
        result = PDFProcessingResult(file_path="test.pdf", full_text=text)
        
        import time
        start = time.time()
        processor._split_paragraphs(result)
        elapsed = time.time() - start
        
        # 应该在合理时间内完成
        assert elapsed < 5.0  # 5 秒
        assert len(result.paragraphs) > 0


# ==================== 测试套件 ====================

if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
