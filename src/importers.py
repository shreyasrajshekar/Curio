import os
import re
import urllib.parse
from typing import Generator, Optional, List
import requests
from bs4 import BeautifulSoup
import pypdf
import docx
from youtube_transcript_api import YouTubeTranscriptApi

class ContentImporter:
    @staticmethod
    def extract_youtube_video_id(url: str) -> Optional[str]:
        """Extracts the 11-character YouTube video ID from a URL."""
        parsed = urllib.parse.urlparse(url)
        if parsed.hostname in ('youtu.be', 'www.youtu.be'):
            return parsed.path.strip('/')
        if parsed.hostname in ('youtube.com', 'www.youtube.com', 'm.youtube.com'):
            query = urllib.parse.parse_qs(parsed.query)
            if 'v' in query:
                return query['v'][0]
            # Handle embed or short URLs
            path_parts = parsed.path.strip('/').split('/')
            if 'embed' in path_parts or 'v' in path_parts:
                return path_parts[-1]
        return None

    @staticmethod
    def fetch_youtube_transcript(url: str) -> str:
        """
        Retrieves the transcript of a YouTube video using youtube-transcript-api.
        Raises an exception if the transcript cannot be fetched.
        """
        video_id = ContentImporter.extract_youtube_video_id(url)
        if not video_id:
            raise ValueError(f"Could not extract YouTube video ID from: {url}")
        
        try:
            transcript_list = YouTubeTranscriptApi.get_transcript(video_id)
            text_parts = [entry['text'] for entry in transcript_list]
            return " ".join(text_parts)
        except Exception as e:
            raise RuntimeError(f"Could not fetch YouTube transcript: {e}")

    @staticmethod
    def fetch_youtube_audio(url: str, temp_dir: str) -> str:
        """
        Downloads the best audio track of a YouTube video using yt-dlp.
        Returns the absolute file path of the downloaded audio.
        """
        import yt_dlp
        video_id = ContentImporter.extract_youtube_video_id(url)
        if not video_id:
            raise ValueError(f"Could not extract YouTube video ID from: {url}")
        
        os.makedirs(temp_dir, exist_ok=True)
        # We specify the filename pattern to be exactly video_id.ext
        outtmpl = os.path.join(temp_dir, f"{video_id}.%(ext)s")
        
        ydl_opts = {
            'format': 'bestaudio/best',
            'outtmpl': outtmpl,
            'quiet': True,
            'no_warnings': True,
        }
        
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=True)
            # Find the actual written filename
            filename = ydl.prepare_filename(info)
            # Due to extension variation (e.g. webm, m4a), find the file in the temp dir
            base_path, _ = os.path.splitext(filename)
            for file in os.listdir(temp_dir):
                full_file = os.path.join(temp_dir, file)
                if full_file.startswith(base_path) and os.path.isfile(full_file):
                    return full_file
            
            if os.path.exists(filename):
                return filename
            raise FileNotFoundError(f"yt-dlp downloaded file not found at {filename}")

    @staticmethod
    def parse_pdf_in_chunks(file_path: str, pages_per_chunk: int = 10) -> Generator[str, None, None]:
        """
        Parses a PDF file page by page and yields text in multi-page chunks.
        """
        if not os.path.exists(file_path):
            raise FileNotFoundError(f"PDF file not found: {file_path}")
            
        with open(file_path, "rb") as f:
            reader = pypdf.PdfReader(f)
            total_pages = len(reader.pages)
            
            chunk_text = []
            for page_num in range(total_pages):
                page = reader.pages[page_num]
                text = page.extract_text() or ""
                chunk_text.append(text)
                
                if (page_num + 1) % pages_per_chunk == 0 or (page_num + 1) == total_pages:
                    yield f"\n--- Page {page_num - len(chunk_text) + 2} to {page_num + 1} ---\n" + "\n".join(chunk_text)
                    chunk_text = []

    @staticmethod
    def parse_docx(file_path: str) -> str:
        """Extracts text from a DOCX file."""
        if not os.path.exists(file_path):
            raise FileNotFoundError(f"DOCX file not found: {file_path}")
            
        doc = docx.Document(file_path)
        full_text = []
        for para in doc.paragraphs:
            full_text.append(para.text)
        return "\n".join(full_text)

    @staticmethod
    def parse_web_article(url: str) -> str:
        """
        Downloads a webpage and extracts its main article text.
        Removes headers, footers, ads, and scripts.
        """
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
        }
        response = requests.get(url, headers=headers, timeout=15)
        response.raise_for_status()
        
        soup = BeautifulSoup(response.text, 'html.parser')
        
        # Strip script and style elements
        for script in soup(["script", "style", "nav", "footer", "header", "noscript"]):
            script.decompose()
            
        # Try to find the article body first
        article_body = None
        for tag in ['article', '[itemprop="articleBody"]', '.article-body', '.post-content', '.entry-content', 'main']:
            found = soup.select(tag)
            if found:
                article_body = found[0]
                break
                
        if not article_body:
            article_body = soup.body if soup.body else soup
            
        # Get text
        text = article_body.get_text(separator='\n')
        
        # Break into lines and remove leading and trailing space on each
        lines = (line.strip() for line in text.splitlines())
        # Break multi-headlines into a line each
        chunks = (phrase.strip() for line in lines for phrase in line.split("  "))
        # Drop blank lines
        clean_text = "\n".join(chunk for chunk in chunks if chunk)
        
        return clean_text
