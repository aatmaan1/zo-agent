"""
File Analyzer
Analyzes uploaded files (PDFs, images, text) and extracts relevant information.
"""

import os
import io
import logging
import tempfile
from typing import Dict, Any, Optional
from pathlib import Path

logger = logging.getLogger(__name__)


class FileAnalyzer:
    """
    Analyzes various file types and extracts content for indexing.
    """
    
    def __init__(self):
        self.supported_types = {
            'text': ['txt', 'md', 'json', 'csv', 'log', 'py', 'js', 'html', 'css'],
            'pdf': ['pdf'],
            'image': ['jpg', 'jpeg', 'png', 'gif', 'bmp', 'webp'],
            'document': ['doc', 'docx', 'xls', 'xlsx', 'ppt', 'pptx']
        }
    
    def analyze(self, file_data: Dict[str, Any], client) -> Dict[str, Any]:
        """
        Analyze a file and return extracted information.
        
        Args:
            file_data: Slack file data dictionary
            client: Slack client for downloading
        
        Returns:
            Analysis results dictionary
        """
        file_id = file_data.get('id')
        filename = file_data.get('name', '')
        filetype = file_data.get('filetype', '').lower()
        mimetype = file_data.get('mimetype', '')
        
        logger.info(f"Analyzing file: {filename} ({filetype})")
        
        analysis = {
            'file_id': file_id,
            'filename': filename,
            'filetype': filetype,
            'mimetype': mimetype,
            'size': file_data.get('size', 0),
            'summary': '',
            'text_content': '',
            'extracted_data': {},
            'error': None
        }
        
        try:
            # Download file content
            file_content = self._download_file(file_data, client)
            
            if not file_content:
                analysis['error'] = 'Failed to download file'
                return analysis
            
            # Analyze based on type
            if filetype in self.supported_types['text']:
                analysis.update(self._analyze_text(file_content, filename))
            
            elif filetype in self.supported_types['pdf']:
                analysis.update(self._analyze_pdf(file_content, filename))
            
            elif filetype in self.supported_types['image']:
                analysis.update(self._analyze_image(file_content, filename))
            
            elif filetype in self.supported_types['document']:
                analysis.update(self._analyze_document(file_content, filename))
            
            else:
                analysis['summary'] = f"File type '{filetype}' not fully supported. Basic metadata extracted."
                analysis['text_content'] = f"File: {filename}"
            
        except Exception as e:
            logger.error(f"Error analyzing file {filename}: {e}")
            analysis['error'] = str(e)
            analysis['summary'] = f"Error analyzing file: {filename}"
        
        return analysis
    
    def _download_file(self, file_data: Dict[str, Any], client) -> Optional[bytes]:
        """
        Download file from Slack.
        
        Args:
            file_data: File data from Slack
            client: Slack client
        
        Returns:
            File content as bytes
        """
        try:
            # Get URL from file data
            url = file_data.get('url_private')
            if not url:
                url = file_data.get('url_private_download')
            
            if not url:
                logger.error("No download URL available")
                return None
            
            # Download using requests with bot token
            import requests
            headers = {'Authorization': f'Bearer {client.token}'}
            response = requests.get(url, headers=headers)
            
            if response.status_code == 200:
                return response.content
            else:
                logger.error(f"Download failed: {response.status_code}")
                return None
                
        except Exception as e:
            logger.error(f"Error downloading file: {e}")
            return None
    
    def _analyze_text(self, content: bytes, filename: str) -> Dict[str, Any]:
        """
        Analyze text files.
        
        Args:
            content: File content bytes
            filename: Original filename
        
        Returns:
            Analysis results
        """
        try:
            # Try different encodings
            for encoding in ['utf-8', 'latin-1', 'cp1252']:
                try:
                    text = content.decode(encoding)
                    break
                except UnicodeDecodeError:
                    continue
            else:
                text = content.decode('utf-8', errors='ignore')
            
            # Generate summary
            lines = text.split('\n')
            summary = self._generate_summary(text, lines)
            
            return {
                'summary': summary,
                'text_content': text[:5000],  # Limit stored text
                'extracted_data': {
                    'line_count': len(lines),
                    'char_count': len(text),
                    'preview': text[:500]
                }
            }
            
        except Exception as e:
            return {
                'summary': f"Text file: {filename}",
                'text_content': '',
                'error': str(e)
            }
    
    def _analyze_pdf(self, content: bytes, filename: str) -> Dict[str, Any]:
        """
        Analyze PDF files.
        
        Args:
            content: File content bytes
            filename: Original filename
        
        Returns:
            Analysis results
        """
        try:
            from pypdf import PdfReader
            
            # Write to temp file
            with tempfile.NamedTemporaryFile(suffix='.pdf', delete=False) as tmp:
                tmp.write(content)
                tmp_path = tmp.name
            
            # Read PDF
            reader = PdfReader(tmp_path)
            
            # Extract text from first few pages
            text_content = ""
            for i, page in enumerate(reader.pages[:5]):
                try:
                    text_content += page.extract_text() + "\n"
                except Exception as e:
                    logger.warning(f"Error extracting page {i}: {e}")
            
            # Clean up
            os.unlink(tmp_path)
            
            # Generate summary
            summary = self._generate_summary(text_content, text_content.split('\n'))
            
            return {
                'summary': f"PDF: {filename} - {summary}",
                'text_content': text_content[:5000],
                'extracted_data': {
                    'page_count': len(reader.pages),
                    'preview': text_content[:500]
                }
            }
            
        except ImportError:
            return {
                'summary': f"PDF file: {filename} (pypdf not installed)",
                'text_content': '',
                'error': 'PDF library not available'
            }
        except Exception as e:
            return {
                'summary': f"PDF file: {filename}",
                'text_content': '',
                'error': str(e)
            }
    
    def _analyze_image(self, content: bytes, filename: str) -> Dict[str, Any]:
        """
        Analyze image files.
        
        Args:
            content: File content bytes
            filename: Original filename
        
        Returns:
            Analysis results
        """
        try:
            from PIL import Image
            import io
            
            # Open image
            img = Image.open(io.BytesIO(content))
            
            # Get basic info
            width, height = img.size
            format_type = img.format
            mode = img.mode
            
            summary = f"Image: {filename} ({width}x{height}, {format_type})"
            
            return {
                'summary': summary,
                'text_content': f"Image file: {filename}",
                'extracted_data': {
                    'width': width,
                    'height': height,
                    'format': format_type,
                    'mode': mode
                }
            }
            
        except ImportError:
            return {
                'summary': f"Image file: {filename} (PIL not installed)",
                'text_content': '',
                'error': 'Image library not available'
            }
        except Exception as e:
            return {
                'summary': f"Image file: {filename}",
                'text_content': '',
                'error': str(e)
            }
    
    def _analyze_document(self, content: bytes, filename: str) -> Dict[str, Any]:
        """
        Analyze Office documents.
        
        Args:
            content: File content bytes
            filename: Original filename
        
        Returns:
            Analysis results
        """
        # For now, just return basic info
        # Could be extended with python-docx, openpyxl, etc.
        return {
            'summary': f"Document: {filename}",
            'text_content': f"Document file: {filename}",
            'extracted_data': {
                'size': len(content)
            }
        }
    
    def _generate_summary(self, text: str, lines: list) -> str:
        """
        Generate a brief summary of text content.
        
        Args:
            text: Full text content
            lines: List of lines
        
        Returns:
            Summary string
        """
        # Take first non-empty line as potential title
        title = ""
        for line in lines[:5]:
            stripped = line.strip()
            if stripped and len(stripped) > 10:
                title = stripped[:100]
                break
        
        if title:
            return f"{title}... ({len(lines)} lines)"
        
        return f"Text document ({len(lines)} lines, {len(text)} chars)"
