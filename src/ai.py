import os
import time
from typing import List, Dict, Any, Tuple, Optional
from pydantic import BaseModel, Field
from google import genai
from google.genai import types
from google.genai.errors import APIError
from src.config import config

# Pydantic Schemas for Structured Output
class ConceptData(BaseModel):
    concept_name: str = Field(description="Name of the concept, cleaned and properly capitalized (e.g. 'Gradient Descent'). Keep it clean and short, never add suffixes or extensions.")
    category: str = Field(description="Subfolder path inside the vault where this belongs, e.g. 'AI/Machine Learning' or 'Programming/Python'. Use standard categories from the settings or suggest a highly logical new subfolder path.")
    definition: str = Field(description="1 to 3 sentences explaining the concept clearly.")
    key_points: List[str] = Field(description="3 to 5 bullet points detailing key facts or properties of the concept.")
    example: Optional[str] = Field(description="A short, clear code snippet, diagram representation, or written example. Keep it very brief.")
    related_concepts: List[str] = Field(description="List of related concept names to link to. Do not include brackets [[ ]], just the concept names themselves.")

class ConceptList(BaseModel):
    concepts: List[ConceptData]

class DuplicateCheck(BaseModel):
    is_duplicate: bool = Field(description="True if the new concept is semantically identical or overlaps >80% with an existing concept in the list.")
    matched_concept: Optional[str] = Field(description="The exact name of the existing concept that it matches, or null if it is unique.")
    reason: str = Field(description="A brief 1-sentence explanation of why it is a duplicate or unique.")

class GeminiClient:
    def __init__(self, api_key: Optional[str] = None, model_name: str = "gemini-2.5-flash"):
        self.api_key = api_key or config.get("gemini_api_key")
        self.model_name = model_name
        self._client = None
        
    @property
    def client(self) -> genai.Client:
        """Lazy initialization of the Gemini GenAI client."""
        if not self.api_key:
            self.api_key = config.get("gemini_api_key")
        if not self.api_key:
            raise ValueError("Gemini API key is not configured. Please set it in Settings.")
        
        if self._client is None:
            self._client = genai.Client(api_key=self.api_key)
        return self._client

    def update_api_key(self, api_key: str) -> None:
        """Update API key and reset client."""
        self.api_key = api_key
        self._client = None

    RETRYABLE_CODES = {429, 500, 502, 503, 504}

    def _generate(self, retries: int = 4, base_delay: float = 2.0, **kwargs):
        """generate_content with exponential backoff on transient API errors
        (rate limits and 'model overloaded' 503s are common on the free tier)."""
        for attempt in range(retries + 1):
            try:
                return self.client.models.generate_content(**kwargs)
            except APIError as e:
                if getattr(e, "code", None) not in self.RETRYABLE_CODES or attempt == retries:
                    raise
                time.sleep(base_delay * (2 ** attempt))

    def extract_concepts_from_text(self, text: str, existing_concepts: List[str]) -> List[Dict[str, Any]]:
        """
        Parses text content and extracts atomic concepts.
        Returns a list of dictionaries matching the ConceptData schema.
        """
        existing_list_str = ", ".join(existing_concepts[:1000]) # Cap it to fit prompt
        system_instruction = (
            "You are a professional academic librarian and knowledge curator. "
            "Your job is to read the provided text and extract ALL important, meaningful, and atomic concepts. "
            "For each concept, you will fill in a structured concept card.\n"
            "CRITICAL RULES:\n"
            "1. Atomic Notes: Each concept note must be short and focused on a single topic (wikipedia page stub style).\n"
            "2. Reuse Existing Concepts: Whenever possible, link and map new concepts to existing concept names if they represent the same idea: "
            f"[{existing_list_str}]. Do not create spelling/casing variations.\n"
            "3. Related Links: Infer relationships to other concepts. In 'related_concepts', suggest other concepts in this document or vault "
            "that relate to the current concept."
        )

        prompt = f"Please extract all concepts from the following text:\n\n{text}"

        try:
            response = self._generate(
                model=self.model_name,
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=ConceptList,
                    system_instruction=system_instruction,
                    temperature=0.1,
                )
            )
            
            # Parse response
            # Since the response schema is ConceptList, response.text is guaranteed to be a JSON matching it
            import json
            data = json.loads(response.text)
            return data.get("concepts", [])
        except APIError as e:
            raise RuntimeError(f"Gemini API Error during extraction: {e}")
        except Exception as e:
            raise RuntimeError(f"Error during concept extraction: {e}")

    def extract_concepts_from_audio(self, audio_path: str, existing_concepts: List[str]) -> List[Dict[str, Any]]:
        """
        Uploads local audio file to Gemini, extracts concepts, and deletes the file from Gemini storage.
        """
        if not os.path.exists(audio_path):
            raise FileNotFoundError(f"Audio file not found: {audio_path}")

        existing_list_str = ", ".join(existing_concepts[:1000])
        system_instruction = (
            "You are an expert librarian transcribing and curating concepts from audio lectures/videos. "
            "Listen to the audio, extract all significant, atomic concepts, and structure them as concept cards.\n"
            "CRITICAL RULES:\n"
            "1. Atomic Notes: Each concept note must be short and focused on a single topic (wikipedia page stub style).\n"
            "2. Reuse Existing Concepts: Map concepts to existing names where possible: "
            f"[{existing_list_str}].\n"
            "3. Related Links: Suggest other concepts from the audio or vault that relate to this concept."
        )

        try:
            # Upload to Gemini File API
            uploaded_file = self.client.files.upload(file=audio_path)
            
            prompt = "Listen to this audio track and extract all distinct educational concepts."
            
            response = self._generate(
                model=self.model_name,
                contents=[uploaded_file, prompt],
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=ConceptList,
                    system_instruction=system_instruction,
                    temperature=0.1,
                )
            )
            
            # Clean up file in Gemini
            try:
                self.client.files.delete(name=uploaded_file.name)
            except Exception as cleanup_err:
                print(f"Failed to delete remote file {uploaded_file.name}: {cleanup_err}")
                
            import json
            data = json.loads(response.text)
            return data.get("concepts", [])
        except APIError as e:
            raise RuntimeError(f"Gemini API Error during audio extraction: {e}")
        except Exception as e:
            raise RuntimeError(f"Error during audio extraction: {e}")

    def check_duplicate_concept(self, new_concept: str, candidate_existing: List[str]) -> Tuple[bool, Optional[str]]:
        """
        Ask Gemini to evaluate whether the new concept is semantically identical to any candidate existing concepts.
        Returns (is_duplicate, matched_concept_name).
        """
        if not candidate_existing:
            return False, None

        candidates_str = ", ".join(candidate_existing)
        prompt = (
            f"New concept: '{new_concept}'\n"
            f"Existing candidates in vault: [{candidates_str}]\n\n"
            "Determine if the new concept is semantically the same as (or overlaps >80% with) any of the existing candidates. "
            "For example, 'Self-Attention' is a duplicate of 'Self Attention' or 'Attention' (master concept). "
            "If it is a duplicate, identify the matched concept. If it is distinct, mark is_duplicate as false."
        )

        try:
            response = self._generate(
                model=self.model_name,
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=DuplicateCheck,
                    temperature=0.1
                )
            )
            import json
            res_data = json.loads(response.text)
            return res_data.get("is_duplicate", False), res_data.get("matched_concept")
        except Exception as e:
            print(f"Error checking duplicate: {e}")
            return False, None

    def merge_notes(self, existing_content: str, new_note_data: Dict[str, Any], template: str) -> str:
        """
        Asks Gemini to merge the new concept data into an existing markdown note content.
        Preserves existing user data while ensuring no duplication and maintaining the template structure.
        """
        system_instruction = (
            "You are an expert librarian responsible for maintaining a clean Obsidian knowledge vault. "
            "Your job is to merge new learning material into an existing Markdown note.\n"
            "RULES:\n"
            "1. STRICTLY PRESERVE USER CONTENT: Do not delete, overwrite, or minimize any custom definitions, "
            "examples, or notes added by the user. Only append or merge details.\n"
            "2. TEMPLATE FIDELITY: Maintain the following template sections in the output:\n"
            "   # [Concept Name]\n"
            "   ## Definition\n"
            "   ## Key Points\n"
            "   ## Example\n"
            "   ## Related\n"
            "3. NO ESSAYS: Keep the note concise (10-20 lines total). Use bullets for key points.\n"
            "4. LINKS: Under the Related section, list all links as Obsidian tags [[Link]]. "
            "Combine the existing links and new links without duplication.\n"
            "5. RAW OUTPUT: Return ONLY the raw markdown note text. DO NOT wrap the output in code blocks (like ```markdown)."
        )

        prompt = (
            f"Existing Note Content:\n```markdown\n{existing_content}\n```\n\n"
            f"New Concept Details to Merge:\n"
            f"Definition: {new_note_data.get('definition')}\n"
            f"Key Points: {', '.join(new_note_data.get('key_points', []))}\n"
            f"Example: {new_note_data.get('example', '')}\n"
            f"Related Concepts: {', '.join(new_note_data.get('related_concepts', []))}\n\n"
            f"Render the final merged note using this template style:\n{template}"
        )

        try:
            response = self._generate(
                model=self.model_name,
                contents=prompt,
                config=types.GenerateContentConfig(
                    system_instruction=system_instruction,
                    temperature=0.2
                )
            )
            content = response.text.strip()
            # Clean up standard wrapping mistakes by LLM
            if content.startswith("```markdown"):
                content = content[11:]
            if content.endswith("```"):
                content = content[:-3]
            return content.strip()
        except Exception as e:
            raise RuntimeError(f"Error merging note content: {e}")
