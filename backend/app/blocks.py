from abc import ABC, abstractmethod
from typing import Dict, Any, Optional
import pandas as pd
import aiohttp
import asyncio
import os
from enum import Enum
import logging
import time
import random
from app.performance_monitor import perf_monitor

logger = logging.getLogger('uvicorn.error')
logger.setLevel(logging.DEBUG)

class BlockType(str, Enum):
    READ_CSV = "read_csv"
    ENRICH_LEAD = "enrich_lead"
    ENRICH_COMPANY = "enrich_company"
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
    
    @perf_monitor.time_async_function("read_csv")
    async def execute(self, df: Optional[pd.DataFrame] = None) -> pd.DataFrame:
        logger.info("Reading file path...")
        file_path = self.parameters.get("file_path")
        container_path = os.path.join("/app/data", file_path)
        if not container_path:
            raise ValueError("file_path parameter is required for Read CSV block")
        
        if not os.path.exists(container_path):
            raise FileNotFoundError(f"CSV file not found.\n Container path: {container_path}\n Host path: {file_path}")
        logger.info(f"Read file!\n Container path: {container_path}\n Host path: {file_path}")
        
        # Read CSV and convert all values to strings
        df = pd.read_csv(container_path)
        return df.astype(str)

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
        
        # Convert column names to lowercase for case-insensitive matching
        columns_lower = {col.lower(): col for col in row.index}
        
        # Map common column names to lead_info fields
        #TODO: why hardcode? Can we use user given columns
        if "name" in columns_lower and pd.notna(row[columns_lower["name"]]):
            lead_info["name"] = str(row[columns_lower["name"]])
        if "first_name" in columns_lower and pd.notna(row[columns_lower["first_name"]]):
            lead_info["first_name"] = str(row[columns_lower["first_name"]])
        if "last_name" in columns_lower and pd.notna(row[columns_lower["last_name"]]):
            lead_info["last_name"] = str(row[columns_lower["last_name"]])
        if "company" in columns_lower and pd.notna(row[columns_lower["company"]]):
            lead_info["company"] = str(row[columns_lower["company"]])
        if "email" in columns_lower and pd.notna(row[columns_lower["email"]]):
            lead_info["email"] = str(row[columns_lower["email"]])
        if "linkedin" in columns_lower and pd.notna(row[columns_lower["linkedin"]]):
            lead_info["linkedin"] = str(row[columns_lower["linkedin"]])
        elif "linkedin_url" in columns_lower and pd.notna(row[columns_lower["linkedin_url"]]):
            lead_info["linkedin"] = str(row[columns_lower["linkedin_url"]])
        if "title" in columns_lower and pd.notna(row[columns_lower["title"]]):
            lead_info["title"] = str(row[columns_lower["title"]])
        if "company_location" in columns_lower and pd.notna(row[columns_lower["company_location"]]):
            lead_info["location"] = str(row[columns_lower["company_location"]])
        elif "location" in columns_lower and pd.notna(row[columns_lower["location"]]):
            lead_info["location"] = str(row[columns_lower["location"]])
        if "phone" in columns_lower and pd.notna(row[columns_lower["phone"]]):
            lead_info["phone"] = str(row[columns_lower["phone"]])
        
        return lead_info
    
    def _build_struct(self) -> Dict[str, Any]:
        """Build struct object for API request"""
        # If struct is provided as a dict, use it directly
        if isinstance(self.struct, dict) and self.struct:
            logger.info(f'Using user-given struct: {self.struct}')
            return self.struct
        
        # Default struct if none provided - collect common fields
        logger.warning('No struct provided. Using the default.')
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
    
    @perf_monitor.time_async_function("enrich_single_lead")
    async def enrich_single_lead(self, session: aiohttp.ClientSession, row: pd.Series) -> Dict[str, Any]:
        """Enrich a single lead with retry logic"""
        url = f"{self.api_base_url}/enrich-lead"
        headers = {
            "x-api-key": self.api_key,
            "Content-Type": "application/json"
        }
        
        # Build request payload according to API spec
        lead_info = self._build_lead_info(row)
        struct = self._build_struct()
        
        logger.info(f"Enriching lead for {lead_info.get('name', 'unknown')}...")

        payload = {
            "lead_info": lead_info,
            "struct": struct
        }
        
        # Add research_plan if provided
        if "research_plan" in self.parameters:
            payload["research_plan"] = self.parameters["research_plan"]
        
        # Retry configuration
        max_retries = 3
        base_delay = 1.0  # 1 second base delay
        max_delay = 60.0  # 60 seconds max delay
        
        api_start_time = time.perf_counter()
        
        for attempt in range(max_retries + 1):
            try:
                # Set timeout to 15 minutes as per API documentation
                timeout = aiohttp.ClientTimeout(total=900)  # 15 minutes
                async with session.post(url, json=payload, headers=headers, timeout=timeout) as response:
                    if response.status == 200:
                        data = await response.json()
                        api_end_time = time.perf_counter()
                        api_duration = (api_end_time - api_start_time) * 1000
                        logger.info(f"API call completed in {api_duration:.2f}ms")
                        logger.info(f"Gathered enriched data for {lead_info.get('name', 'unknown')}!")
                        logger.info(f'Datatype: {type(data)}')
                        return data
                    elif response.status in [429, 502, 503, 504]:  # Retryable status codes
                        error_text = await response.text()
                        if attempt < max_retries:
                            delay = min(base_delay * (2 ** attempt) + random.uniform(0, 1), max_delay)
                            logger.warning(f"API error {response.status}, retrying in {delay:.2f}s (attempt {attempt + 1}/{max_retries + 1}): {error_text}")
                            await asyncio.sleep(delay)
                            continue
                        else:
                            return {"error": f"API error after {max_retries + 1} attempts: {response.status} - {error_text}"}
                    else:
                        error_text = await response.text()
                        return {"error": f"API error: {response.status} - {error_text}"}
            except asyncio.TimeoutError:
                if attempt < max_retries:
                    delay = min(base_delay * (2 ** attempt) + random.uniform(0, 1), max_delay)
                    logger.warning(f"Request timeout, retrying in {delay:.2f}s (attempt {attempt + 1}/{max_retries + 1})")
                    await asyncio.sleep(delay)
                    continue
                else:
                    return {"error": f"Request timeout after {max_retries + 1} attempts - enrich-lead endpoint can take up to 15 minutes"}
            except aiohttp.ClientError as e:
                if attempt < max_retries:
                    delay = min(base_delay * (2 ** attempt) + random.uniform(0, 1), max_delay)
                    logger.warning(f"Client error, retrying in {delay:.2f}s (attempt {attempt + 1}/{max_retries + 1}): {str(e)}")
                    await asyncio.sleep(delay)
                    continue
                else:
                    return {"error": f"Client error after {max_retries + 1} attempts: {str(e)}"}
            except Exception as e:
                return {"error": str(e)}
        
        return {"error": "Unexpected error in retry logic"}
    
    @perf_monitor.time_async_function("enrich_lead")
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
                        if key not in result_df.columns:
                            result_df[key] = None
                        result_df.at[df.index[idx], key] = str(value) if value is not None else None
                    
                    # Also store notes and confidence_score if available
                    if "notes" in result:
                        if "enriched_notes" not in result_df.columns:
                            result_df["enriched_notes"] = None
                        result_df.at[df.index[idx], "enriched_notes"] = str(result["notes"])
                    
                    if "confidence_score" in result:
                        if "enriched_confidence_score" not in result_df.columns:
                            result_df["enriched_confidence_score"] = None
                        result_df.at[df.index[idx], "enriched_confidence_score"] = str(result["confidence_score"])
                else:
                    # Store error in a column
                    if "enrich_error" not in result_df.columns:
                        result_df["enrich_error"] = None
                    result_df.at[df.index[idx], "enrich_error"] = str(result["error"])
        
        # Return the dataframe with all values converted to strings
        return result_df.astype(str)

class EnrichCompanyBlock(Block):
    ### TODO ###
    def __init__(self, parameters: Dict[str, Any]):
        super().__init__(BlockType.ENRICH_LEAD, parameters)
        self.api_key = os.getenv("SIXTYFOUR_API_KEY")
        self.api_base_url = os.getenv("SIXTYFOUR_API_BASE_URL", "https://api.sixtyfour.ai")
        # struct defines what fields to collect - can be a dict or list of field descriptions
        self.struct = self.parameters.get("struct", {})

    def _build_lead():
        ### TODO ###
        return

    def _build_struct(self) -> Dict[str, Any]:
        """Build struct object for API request"""
        # If struct is provided as a dict, use it directly
        if isinstance(self.struct, dict) and self.struct:
            logger.info(f'Using user-given struct: {self.struct}')
            return self.struct
        
        # Default struct if none provided - collect common fields
        logger.warning('No struct provided. Using the default.')
        return {
            "instagram_url": "Instagram url for the photography company",
            "num_employees": "How many employees work there, give approximation if you don't have exact number",
        }
    
    async def enrich_single_company(self, session: aiohttp.ClientSession, row: pd.Series) -> Dict[str, Any]:
        """Enrich a single lead"""
        url = f"{self.api_base_url}/enrich-company"
        headers = {
            "x-api-key": self.api_key,
            "Content-Type": "application/json"
        }
        
        # Build request payload according to API spec
        lead_info = self._build_lead(row)
        struct = self._build_struct()
        
        logger.info(f"Enriching company info for {lead_info['company_name']}...") # ensure 'company_name' is key in lead_info


        payload = {
            "lead_info": lead_info,
            "struct": struct
        }
        
        # Add research_plan if provided
        if "research_plan" in self.parameters:
            payload["research_plan"] = self.parameters["research_plan"] # TODO: what is a research plan in the 64 api?
        
        try:
            # Set timeout to 15 minutes as per API documentation
            timeout = aiohttp.ClientTimeout(total=900)  # 15 minutes
            async with session.post(url, json=payload, headers=headers, timeout=timeout) as response:
                if response.status == 200:
                    data = await response.json()
                    logger.info(f"Gathered enriched company data for {lead_info['company_name']}!")
                    logger.info(f'Datatype: {type(data)}')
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
            raise ValueError("Dataframe is required for Enrich Company block")
        
        if not self.api_key:
            raise ValueError("SIXTYFOUR_API_KEY environment variable is not set")
        
        # Create a copy to avoid modifying the original
        result_df = df.copy()
        
        # Use async session for parallel API calls
        async with aiohttp.ClientSession() as session:
            # Create tasks for all rows
            tasks = [self.enrich_single_company(session, row) for _, row in df.iterrows()]
            results = await asyncio.gather(*tasks)
            
            # Merge results back into dataframe
            for idx, result in enumerate(results):
                if "error" not in result:
                    # Extract structured_data from response
                    structured_data = result.get("structured_data", {})
                    
                    ### TODO ###
                    '''For each new 'lead' in the response, we create a new row if that person did not exist in the Df before'''
                    '''Or we can create a new DF for just the companies we found and their details'''

        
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
        # TODO: a more robust lead will iterate over all columns and use that to build the lead
        lead = {}
        
        # Convert column names to lowercase for case-insensitive matching
        columns_lower = {col.lower(): col for col in row.index}
        
        # Handle name field - can be full name or split
        if "name" in columns_lower and pd.notna(row[columns_lower["name"]]):
            lead["name"] = str(row[columns_lower["name"]])
        elif "first_name" in columns_lower or "last_name" in columns_lower:
            name_parts = []
            if "first_name" in columns_lower and pd.notna(row[columns_lower["first_name"]]):
                name_parts.append(str(row[columns_lower["first_name"]]))
            if "last_name" in columns_lower and pd.notna(row[columns_lower["last_name"]]):
                name_parts.append(str(row[columns_lower["last_name"]]))
            if name_parts:
                lead["name"] = " ".join(name_parts)
        
        if "company" in columns_lower and pd.notna(row[columns_lower["company"]]):
            lead["company"] = str(row[columns_lower["company"]])
        if "title" in columns_lower and pd.notna(row[columns_lower["title"]]):
            lead["title"] = str(row[columns_lower["title"]])
        if "phone" in columns_lower and pd.notna(row[columns_lower["phone"]]):
            lead["phone"] = str(row[columns_lower["phone"]])
        if "linkedin" in columns_lower and pd.notna(row[columns_lower["linkedin"]]):
            lead["linkedin"] = str(row[columns_lower["linkedin"]])
        elif "linkedin_url" in columns_lower and pd.notna(row[columns_lower["linkedin_url"]]):
            lead["linkedin"] = str(row[columns_lower["linkedin_url"]])
        
        return lead
    
    async def find_email_for_lead(self, session: aiohttp.ClientSession, row: pd.Series) -> Dict[str, Any]:
        """Find email for a single lead with retry logic"""
        url = f"{self.api_base_url}/find-email" 
        headers = {
            "x-api-key": self.api_key,
            "Content-Type": "application/json"
        }
        
        # Build request payload according to API spec
        lead = self._build_lead(row)

        # NOTE: the backend assumes the csv has the column 'name'!
        logger.info(f"Finding email for {lead.get('name', 'unknown')}...")

        payload = {
            "lead": lead,
            "mode": self.mode
        }
        
        # Retry configuration
        max_retries = 3
        base_delay = 1.0  # 1 second base delay
        max_delay = 60.0  # 60 seconds max delay
        
        api_start_time = time.perf_counter()
        
        for attempt in range(max_retries + 1):
            try:
                async with session.post(url, json=payload, headers=headers) as response:
                    if response.status == 200:
                        data = await response.json()
                        api_end_time = time.perf_counter()
                        api_duration = (api_end_time - api_start_time) * 1000
                        logger.info(f"API call completed in {api_duration:.2f}ms")
                        logger.info(f"Found email for {lead.get('name', 'unknown')}!")
                        return data
                    elif response.status in [429, 502, 503, 504]:  # Retryable status codes
                        error_text = await response.text()
                        if attempt < max_retries:
                            delay = min(base_delay * (2 ** attempt) + random.uniform(0, 1), max_delay)
                            logger.warning(f"API error {response.status}, retrying in {delay:.2f}s (attempt {attempt + 1}/{max_retries + 1}): {error_text}")
                            await asyncio.sleep(delay)
                            continue
                        else:
                            return {"error": f"API error after {max_retries + 1} attempts: {response.status} - {error_text}"}
                    else:
                        error_text = await response.text()
                        return {"error": f"API error: {response.status} - {error_text}"}
            except aiohttp.ClientError as e:
                if attempt < max_retries:
                    delay = min(base_delay * (2 ** attempt) + random.uniform(0, 1), max_delay)
                    logger.warning(f"Client error, retrying in {delay:.2f}s (attempt {attempt + 1}/{max_retries + 1}): {str(e)}")
                    await asyncio.sleep(delay)
                    continue
                else:
                    return {"error": f"Client error after {max_retries + 1} attempts: {str(e)}"}
            except Exception as e:
                return {"error": str(e)}
        
        return {"error": "Unexpected error in retry logic"}
    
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
                        result_df.at[df.index[idx], "found_email"] = str(found_email)
                    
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
                    result_df.at[df.index[idx], "find_email_error"] = str(result["error"])
        
        # Return the dataframe with all values converted to strings
        return result_df.astype(str)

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
                
        try:
            logger.info(f'Filtering dataframe with condition {condition}')
            # Create a safe evaluation environment
            filtered_mask = eval(condition)
            
            if isinstance(filtered_mask, pd.Series) and filtered_mask.dtype == bool:
                filtered_df = df[filtered_mask]
                # Convert all values to strings for consistent handling
                filtered_df = filtered_df.astype(str)
                logger.info(f'Filtered! Kept {len(filtered_df)} out of {len(df)} rows.')
                return filtered_df
            else:
                raise ValueError("Filter condition must evaluate to a boolean Series")
        except Exception as e:
            logger.error(f"Error evaluating filter condition: {str(e)}")
            logger.error(f"Condition was: {condition}")
            logger.error(f"DataFrame columns: {df.columns.tolist()}")
            # Add sample values for debugging if the column exists
            if 'is_American' in df.columns:
                logger.error(f"Sample values for 'is_American': {df['is_American'].head().tolist()}")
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
        
        container_path = os.path.join("/app/data", file_path)

        logger.info(f'Saving dataframe. Container path: {container_path}\n Host path: {file_path}')

        # Ensure output directory exists
        os.makedirs(os.path.dirname(container_path) if os.path.dirname(container_path) else ".", exist_ok=True)
        
        # Save to CSV
        df.to_csv(container_path, index=False)
        
        # Return the dataframe unchanged (for chaining) - ensure all values are strings
        logger.info('Saved!')
        return df.astype(str)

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
    elif block_type == BlockType.ENRICH_COMPANY:
        return EnrichCompanyBlock(parameters)
    else:
        raise ValueError(f"Block type {block_type} not implemented")

