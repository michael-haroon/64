from abc import ABC, abstractmethod
from typing import Dict, Any, Optional
import pandas as pd
import aiohttp
import asyncio
import os
from enum import Enum

class BlockType(str, Enum):
    READ_CSV = "read_csv"
    ENRICH_LEAD = "enrich_lead"
    FIND_EMAIL = "find_email"
    FILTER = "filter"
    SAVE_CSV = "save_csv"

class Block(ABC):
    """Base class for all workflow blocks"""
    
    def __init__(self, block_type: BlockType, parameters: Dict[str, Any]):
        self.block_type = block_type
        self.parameters = parameters
    
    @abstractmethod
    async def execute(self, df: Optional[pd.DataFrame] = None) -> pd.DataFrame:
        """Execute the block and return the resulting dataframe"""
        pass

class ReadCSVBlock(Block):
    """Read CSV file into dataframe"""
    
    def __init__(self, parameters: Dict[str, Any]):
        super().__init__(BlockType.READ_CSV, parameters)
    
    async def execute(self, df: Optional[pd.DataFrame] = None) -> pd.DataFrame:
        file_path = self.parameters.get("file_path")
        if not file_path:
            raise ValueError("file_path parameter is required for Read CSV block")
        
        if not os.path.exists(file_path):
            raise FileNotFoundError(f"CSV file not found: {file_path}")
        
        return pd.read_csv(file_path)

class EnrichLeadBlock(Block):
    """Enrich lead data using Sixtyfour API"""
    
    def __init__(self, parameters: Dict[str, Any]):
        super().__init__(BlockType.ENRICH_LEAD, parameters)
        self.api_key = os.getenv("SIXTYFOUR_API_KEY")
        self.api_base_url = os.getenv("SIXTYFOUR_API_BASE_URL", "https://api.sixtyfour.ai")
        # struct defines what fields to collect - can be a dict or list of field descriptions
        self.struct = self.parameters.get("struct", {})
    
    def _build_lead_info(self, row: pd.Series) -> Dict[str, Any]:
        """Build lead_info object from dataframe row"""
        lead_info = {}
        
        # Map common column names to lead_info fields
        if "name" in row.index and pd.notna(row["name"]):
            lead_info["name"] = str(row["name"])
        if "first_name" in row.index and pd.notna(row["first_name"]):
            lead_info["first_name"] = str(row["first_name"])
        if "last_name" in row.index and pd.notna(row["last_name"]):
            lead_info["last_name"] = str(row["last_name"])
        if "company" in row.index and pd.notna(row["company"]):
            lead_info["company"] = str(row["company"])
        if "email" in row.index and pd.notna(row["email"]):
            lead_info["email"] = str(row["email"])
        if "linkedin" in row.index and pd.notna(row["linkedin"]):
            lead_info["linkedin"] = str(row["linkedin"])
        elif "linkedin_url" in row.index and pd.notna(row["linkedin_url"]):
            lead_info["linkedin"] = str(row["linkedin_url"])
        if "title" in row.index and pd.notna(row["title"]):
            lead_info["title"] = str(row["title"])
        if "company_location" in row.index and pd.notna(row["company_location"]):
            lead_info["location"] = str(row["company_location"])
        elif "location" in row.index and pd.notna(row["location"]):
            lead_info["location"] = str(row["location"])
        if "phone" in row.index and pd.notna(row["phone"]):
            lead_info["phone"] = str(row["phone"])
        
        return lead_info
    
    def _build_struct(self) -> Dict[str, Any]:
        """Build struct object for API request"""
        # If struct is provided as a dict, use it directly
        if isinstance(self.struct, dict) and self.struct:
            return self.struct
        
        # Default struct if none provided - collect common fields
        return {
            "name": "The individual's full name",
            "email": "The individual's email address",
            "phone": "The individual's phone number",
            "company": "The company the individual is associated with",
            "title": "The individual's job title",
            "linkedin": "LinkedIn URL for the person",
            "website": "Company website URL",
            "location": "The individual's location and/or company location",
            "industry": "Industry the person operates in"
        }
    
    async def enrich_single_lead(self, session: aiohttp.ClientSession, row: pd.Series) -> Dict[str, Any]:
        """Enrich a single lead"""
        url = f"{self.api_base_url}/enrich-lead"
        headers = {
            "x-api-key": self.api_key,
            "Content-Type": "application/json"
        }
        
        # Build request payload according to API spec
        lead_info = self._build_lead_info(row)
        struct = self._build_struct()
        
        payload = {
            "lead_info": lead_info,
            "struct": struct
        }
        
        # Add research_plan if provided
        if "research_plan" in self.parameters:
            payload["research_plan"] = self.parameters["research_plan"]
        
        try:
            # Set timeout to 15 minutes as per API documentation
            timeout = aiohttp.ClientTimeout(total=900)  # 15 minutes
            async with session.post(url, json=payload, headers=headers, timeout=timeout) as response:
                if response.status == 200:
                    data = await response.json()
                    return data
                else:
                    error_text = await response.text()
                    return {"error": f"API error: {response.status} - {error_text}"}
        except asyncio.TimeoutError:
            return {"error": "Request timeout - enrich-lead endpoint can take up to 15 minutes"}
        except Exception as e:
            return {"error": str(e)}
    
    async def execute(self, df: Optional[pd.DataFrame] = None) -> pd.DataFrame:
        if df is None or df.empty:
            raise ValueError("Dataframe is required for Enrich Lead block")
        
        if not self.api_key:
            raise ValueError("SIXTYFOUR_API_KEY environment variable is not set")
        
        # Create a copy to avoid modifying the original
        result_df = df.copy()
        
        # Use async session for parallel API calls
        async with aiohttp.ClientSession() as session:
            # Create tasks for all rows
            tasks = [self.enrich_single_lead(session, row) for _, row in df.iterrows()]
            results = await asyncio.gather(*tasks)
            
            # Merge results back into dataframe
            for idx, result in enumerate(results):
                if "error" not in result:
                    # Extract structured_data from response
                    structured_data = result.get("structured_data", {})
                    
                    # Add each field from structured_data to the dataframe
                    for key, value in structured_data.items():
                        col_name = f"enriched_{key}"
                        if col_name not in result_df.columns:
                            result_df[col_name] = None
                        result_df.at[df.index[idx], col_name] = value
                    
                    # Also store notes and confidence_score if available
                    if "notes" in result:
                        if "enriched_notes" not in result_df.columns:
                            result_df["enriched_notes"] = None
                        result_df.at[df.index[idx], "enriched_notes"] = result["notes"]
                    
                    if "confidence_score" in result:
                        if "enriched_confidence_score" not in result_df.columns:
                            result_df["enriched_confidence_score"] = None
                        result_df.at[df.index[idx], "enriched_confidence_score"] = result["confidence_score"]
                else:
                    # Store error in a column
                    if "enrich_error" not in result_df.columns:
                        result_df["enrich_error"] = None
                    result_df.at[df.index[idx], "enrich_error"] = result["error"]
        
        return result_df

class FindEmailBlock(Block):
    """Find email addresses using Sixtyfour API"""
    
    def __init__(self, parameters: Dict[str, Any]):
        super().__init__(BlockType.FIND_EMAIL, parameters)
        self.api_key = os.getenv("SIXTYFOUR_API_KEY")
        self.api_base_url = os.getenv("SIXTYFOUR_API_BASE_URL", "https://api.sixtyfour.ai")
        self.mode = self.parameters.get("mode", "PROFESSIONAL")  # PROFESSIONAL or PERSONAL
    
    def _build_lead(self, row: pd.Series) -> Dict[str, Any]:
        """Build lead object from dataframe row"""
        lead = {}
        
        # Handle name field - can be full name or split
        if "name" in row.index and pd.notna(row["name"]):
            lead["name"] = str(row["name"])
        elif "first_name" in row.index or "last_name" in row.index:
            name_parts = []
            if "first_name" in row.index and pd.notna(row["first_name"]):
                name_parts.append(str(row["first_name"]))
            if "last_name" in row.index and pd.notna(row["last_name"]):
                name_parts.append(str(row["last_name"]))
            if name_parts:
                lead["name"] = " ".join(name_parts)
        
        if "company" in row.index and pd.notna(row["company"]):
            lead["company"] = str(row["company"])
        if "title" in row.index and pd.notna(row["title"]):
            lead["title"] = str(row["title"])
        if "phone" in row.index and pd.notna(row["phone"]):
            lead["phone"] = str(row["phone"])
        if "linkedin" in row.index and pd.notna(row["linkedin"]):
            lead["linkedin"] = str(row["linkedin"])
        elif "linkedin_url" in row.index and pd.notna(row["linkedin_url"]):
            lead["linkedin"] = str(row["linkedin_url"])
        
        return lead
    
    async def find_email_for_lead(self, session: aiohttp.ClientSession, row: pd.Series) -> Dict[str, Any]:
        """Find email for a single lead"""
        url = f"{self.api_base_url}/find-email"
        headers = {
            "x-api-key": self.api_key,
            "Content-Type": "application/json"
        }
        
        # Build request payload according to API spec
        lead = self._build_lead(row)
        
        payload = {
            "lead": lead,
            "mode": self.mode
        }
        
        try:
            async with session.post(url, json=payload, headers=headers) as response:
                if response.status == 200:
                    data = await response.json()
                    return data
                else:
                    error_text = await response.text()
                    return {"error": f"API error: {response.status} - {error_text}"}
        except Exception as e:
            return {"error": str(e)}
    
    def _extract_email_from_result(self, result: Dict[str, Any]) -> Optional[str]:
        """Extract the first valid email from API response"""
        # Email field contains list of tuples: [["email@example.com", "OK", "COMPANY"]]
        if "email" in result and isinstance(result["email"], list) and len(result["email"]) > 0:
            # Get first email tuple
            email_tuple = result["email"][0]
            if isinstance(email_tuple, list) and len(email_tuple) > 0:
                return email_tuple[0]  # First element is the email address
        
        # In PERSONAL mode, also check personal_email
        if self.mode == "PERSONAL" and "personal_email" in result:
            if isinstance(result["personal_email"], list) and len(result["personal_email"]) > 0:
                email_tuple = result["personal_email"][0]
                if isinstance(email_tuple, list) and len(email_tuple) > 0:
                    return email_tuple[0]
        
        return None
    
    async def execute(self, df: Optional[pd.DataFrame] = None) -> pd.DataFrame:
        if df is None or df.empty:
            raise ValueError("Dataframe is required for Find Email block")
        
        if not self.api_key:
            raise ValueError("SIXTYFOUR_API_KEY environment variable is not set")
        
        result_df = df.copy()
        
        async with aiohttp.ClientSession() as session:
            # Process rows in parallel
            tasks = [self.find_email_for_lead(session, row) for _, row in df.iterrows()]
            results = await asyncio.gather(*tasks)
            
            # Merge results back into dataframe
            for idx, result in enumerate(results):
                if "error" not in result:
                    # Extract email from result
                    found_email = self._extract_email_from_result(result)
                    if found_email:
                        if "found_email" not in result_df.columns:
                            result_df["found_email"] = None
                        result_df.at[df.index[idx], "found_email"] = found_email
                    
                    # Store full email data for reference
                    if "email" in result:
                        if "found_email_data" not in result_df.columns:
                            result_df["found_email_data"] = None
                        result_df.at[df.index[idx], "found_email_data"] = str(result["email"])
                    
                    if self.mode == "PERSONAL" and "personal_email" in result:
                        if "found_personal_email_data" not in result_df.columns:
                            result_df["found_personal_email_data"] = None
                        result_df.at[df.index[idx], "found_personal_email_data"] = str(result["personal_email"])
                else:
                    if "find_email_error" not in result_df.columns:
                        result_df["find_email_error"] = None
                    result_df.at[df.index[idx], "find_email_error"] = result["error"]
        
        return result_df

class FilterBlock(Block):
    """Filter dataframe rows based on conditions"""
    
    def __init__(self, parameters: Dict[str, Any]):
        super().__init__(BlockType.FILTER, parameters)
    
    async def execute(self, df: Optional[pd.DataFrame] = None) -> pd.DataFrame:
        if df is None or df.empty:
            raise ValueError("Dataframe is required for Filter block")
        
        condition = self.parameters.get("condition")
        if not condition:
            raise ValueError("condition parameter is required for Filter block")
        
        # Safely evaluate the filter condition
        # The condition should be a pandas expression like "df['name'].str.contains('64')"
        try:
            # Replace 'df' in the condition with the actual dataframe
            # This is a simplified approach - in production, you'd want more robust parsing
            filtered_df = eval(condition, {"df": df, "pd": pd, "__builtins__": {}})
            
            # If the result is a boolean series, use it to filter
            if isinstance(filtered_df, pd.Series) and filtered_df.dtype == bool:
                return df[filtered_df]
            else:
                raise ValueError("Filter condition must evaluate to a boolean Series")
        except Exception as e:
            raise ValueError(f"Invalid filter condition: {str(e)}")

class SaveCSVBlock(Block):
    """Save dataframe to CSV file"""
    
    def __init__(self, parameters: Dict[str, Any]):
        super().__init__(BlockType.SAVE_CSV, parameters)
    
    async def execute(self, df: Optional[pd.DataFrame] = None) -> pd.DataFrame:
        if df is None or df.empty:
            raise ValueError("Dataframe is required for Save CSV block")
        
        file_path = self.parameters.get("file_path")
        if not file_path:
            raise ValueError("file_path parameter is required for Save CSV block")
        
        # Ensure output directory exists
        os.makedirs(os.path.dirname(file_path) if os.path.dirname(file_path) else ".", exist_ok=True)
        
        # Save to CSV
        df.to_csv(file_path, index=False)
        
        # Return the dataframe unchanged (for chaining)
        return df

def create_block(block_config: Dict[str, Any]) -> Block:
    """Factory function to create a block from configuration"""
    block_type_str = block_config.get("type")
    parameters = block_config.get("parameters", {})
    
    try:
        block_type = BlockType(block_type_str)
    except ValueError:
        raise ValueError(f"Unknown block type: {block_type_str}")
    
    if block_type == BlockType.READ_CSV:
        return ReadCSVBlock(parameters)
    elif block_type == BlockType.ENRICH_LEAD:
        return EnrichLeadBlock(parameters)
    elif block_type == BlockType.FIND_EMAIL:
        return FindEmailBlock(parameters)
    elif block_type == BlockType.FILTER:
        return FilterBlock(parameters)
    elif block_type == BlockType.SAVE_CSV:
        return SaveCSVBlock(parameters)
    else:
        raise ValueError(f"Block type {block_type} not implemented")

