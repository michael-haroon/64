import os
import pandas as pd
import json
import asyncio
import logging
import time
import random
from typing import Dict, Any, Optional
from abc import ABC, abstractmethod
from enum import Enum
import aiohttp

from .performance_monitor import perf_monitor
from .telemetry import telemetry
from .schemas import convert_enriched_data, schema_registry

logger = logging.getLogger(__name__)

import os

def get_data_path(file_path: str) -> str:
    """Resolve file paths - use absolute paths directly, fallback to /app/data for relative paths."""
    
    # If absolute path, return as-is
    if os.path.isabs(file_path):
        return file_path
    
    # For relative paths, use /app/data as base
    return os.path.join("/app/data", file_path)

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
        # Optional schema mapping for CSV columns
        self.column_schemas = self.parameters.get("column_schemas", {})
    
    def register_column_schema(self, column_name: str, data_type: str, required: bool = False, 
                             description: Optional[str] = None, validation_rules: Optional[Dict[str, Any]] = None):
        """
        Register a schema for a specific CSV column.
        This allows users to specify how certain columns should be converted when reading CSV.
        
        Args:
            column_name: Name of the CSV column
            data_type: Data type ('string', 'integer', 'float', 'boolean', 'date', 'email', 'phone', 'url', 'json')
            required: Whether the column is required
            description: Optional description
            validation_rules: Optional validation rules
        """
        from .schemas import register_custom_schema, DataType
        
        try:
            dtype = DataType(data_type.lower())
            register_custom_schema(column_name, dtype, required, description, validation_rules)
            self.column_schemas[column_name] = {
                'data_type': data_type,
                'required': required,
                'description': description,
                'validation_rules': validation_rules
            }
            logger.info(f"Registered CSV column schema for '{column_name}' with type '{data_type}'")
        except ValueError as e:
            logger.error(f"Failed to register schema for column '{column_name}': {str(e)}")
            raise ValueError(f"Invalid data type '{data_type}'. Must be one of: {[t.value for t in DataType]}")
    
    def _apply_column_schemas(self, df: pd.DataFrame) -> pd.DataFrame:
        """Apply schema conversion to DataFrame columns"""
        if df.empty:
            return df
        
        # Register schemas from column_schemas parameter
        if self.column_schemas:
            for column_name, schema_config in self.column_schemas.items():
                if column_name in df.columns:
                    self.register_column_schema(
                        column_name=column_name,
                        data_type=schema_config['data_type'],
                        required=schema_config.get('required', False),
                        description=schema_config.get('description'),
                        validation_rules=schema_config.get('validation_rules')
                    )
        
        # Convert each column using schema registry
        result_df = df.copy()
        conversion_summary = {}
        
        for column in df.columns:
            if column in result_df.columns:
                # Convert column values using schema
                converted_values = []
                schema = schema_registry.get_schema(column)
                
                for value in df[column]:
                    if pd.isna(value):
                        converted_values.append(None)
                    else:
                        if schema:
                            converted_value = schema.convert_value(value)
                            converted_values.append(converted_value)
                            
                            # Track type changes
                            if type(value) != type(converted_value):
                                if column not in conversion_summary:
                                    conversion_summary[column] = set()
                                conversion_summary[column].add(f"{type(value).__name__} -> {type(converted_value).__name__}")
                        else:
                            converted_values.append(value)
                
                result_df[column] = converted_values
        
        # Log conversion summary
        if conversion_summary:
            summary_str = {}
            for col, changes in conversion_summary.items():
                summary_str[col] = ", ".join(changes)
            logger.info(f"CSV column conversions: {summary_str}")
        
        return result_df
    
    @perf_monitor.time_async_function("read_csv")
    async def execute(self, df: Optional[pd.DataFrame] = None) -> pd.DataFrame:
        logger.info("Reading file path...")
        file_path = self.parameters.get("file_path")
        
        if not file_path:
            raise ValueError("file_path parameter is required for Read CSV block")
        
        # Resolve path (works both in Docker and local testing)
        resolved_path = get_data_path(file_path)
        
        # Check if file exists
        if not os.path.exists(resolved_path):
            raise FileNotFoundError(f"CSV file not found.\n Resolved path: {resolved_path}\n Original path: {file_path}")

        # Check if file is csv
        if not resolved_path.endswith('.csv'):
            raise ValueError("File must have .csv extension")
        
        # Read CSV
        df = pd.read_csv(resolved_path)

        if df.empty:
            raise ValueError("Read CSV, but CSV is empty")
        
        logger.info(f"Read file!\n Resolved path: {resolved_path}\n Original path: {file_path}")
        
        # Apply schema conversion to standardize data
        df = self._apply_column_schemas(df)
        
        logger.info(f"Applied schema conversion to CSV data. Final shape: {df.shape}")
        return df

class EnrichLeadBlock(Block):
    """Enrich lead data using Sixtyfour API"""
    
    def __init__(self, parameters: Dict[str, Any]):
        super().__init__(BlockType.ENRICH_LEAD, parameters)
        self.api_key = os.getenv("SIXTYFOUR_API_KEY")
        self.api_base_url = os.getenv("SIXTYFOUR_API_BASE_URL", "https://api.sixtyfour.ai")
        # struct defines what fields to collect - can be a dict or list of field descriptions
        self.struct = self.parameters.get("struct", {})
    
    def register_field_schema(self, field_name: str, data_type: str, required: bool = False, 
                             description: Optional[str] = None, validation_rules: Optional[Dict[str, Any]] = None):
        """
        Register a custom schema for a specific field.
        This allows users to specify how certain fields should be converted.
        
        Args:
            field_name: Name of the field
            data_type: Data type ('string', 'integer', 'float', 'boolean', 'date', 'email', 'phone', 'url', 'json')
            required: Whether the field is required
            description: Optional description
            validation_rules: Optional validation rules
        """
        from .schemas import register_custom_schema, DataType
        
        try:
            dtype = DataType(data_type.lower())
            register_custom_schema(field_name, dtype, required, description, validation_rules)
            logger.info(f"Registered custom schema for field '{field_name}' with type '{data_type}'")
        except ValueError as e:
            logger.error(f"Failed to register schema for field '{field_name}': {str(e)}")
            raise ValueError(f"Invalid data type '{data_type}'. Must be one of: {[t.value for t in DataType]}")
    
    def _build_lead_info(self, row: pd.Series) -> Dict[str, Any]:
        """
        Build lead_info from a dataframe row.
        Passes through all user-provided columns exactly as-is.
        Drops empty/NaN values.
        """
        lead = {}

        for col, val in row.items():
            if pd.notna(val):
                lead[col] = str(val)  # Convert to string for JSON serialization

        return lead
    
    def _build_struct(self) -> Dict[str, Any]:
        """Build struct object for API request and register schemas"""
        # If struct is provided as a dict, use it directly
        if isinstance(self.struct, dict) and self.struct:
            logger.info(f'Using user-given struct: {self.struct}')
            
            # Register schemas for fields in struct based on field names and descriptions
            self._register_schemas_from_struct(self.struct)
            
            return self.struct
        
        # Raise error if no struct provided
        raise ValueError("struct parameter is required for Enrich Lead block")
    
    def _register_schemas_from_struct(self, struct: Dict[str, Any]):
        """Register schemas for fields based on struct field names and descriptions"""
        from .schemas import DataType
        
        for field_name, description in struct.items():
            # Try to infer data type from field name and description
            if isinstance(description, str):
                desc_lower = description.lower()
                
                # Age-related fields
                if any(word in field_name.lower() for word in ['age', 'years', 'old']) or any(word in desc_lower for word in ['age', 'years', 'old']):
                    self.register_field_schema(field_name, DataType.INTEGER, False, description)
                
                # Email fields
                elif 'email' in field_name.lower() or 'email' in desc_lower:
                    self.register_field_schema(field_name, DataType.EMAIL, False, description)
                
                # Phone fields
                elif any(word in field_name.lower() for word in ['phone', 'mobile', 'cell']) or any(word in desc_lower for word in ['phone', 'mobile', 'cell']):
                    self.register_field_schema(field_name, DataType.PHONE, False, description)
                
                # URL fields
                elif any(word in field_name.lower() for word in ['url', 'website', 'linkedin', 'twitter']) or any(word in desc_lower for word in ['url', 'website', 'linkedin', 'twitter']):
                    self.register_field_schema(field_name, DataType.URL, False, description)
                
                # Number/count fields
                elif any(word in field_name.lower() for word in ['count', 'number', 'total', 'employees', 'revenue', 'salary']) or any(word in desc_lower for word in ['number', 'count', 'how many']):
                    self.register_field_schema(field_name, DataType.INTEGER, False, description)
                
                # Boolean fields
                elif any(word in field_name.lower() for word in ['active', 'verified', 'confirmed', 'enabled']) or any(word in desc_lower for word in ['is', 'has', 'whether']):
                    self.register_field_schema(field_name, DataType.BOOLEAN, False, description)
                
                # Score/percentage fields
                elif any(word in field_name.lower() for word in ['score', 'percentage', 'rate', 'confidence']) or any(word in desc_lower for word in ['score', 'percentage', 'confidence']):
                    self.register_field_schema(field_name, DataType.FLOAT, False, description)
                
                # Date fields
                elif any(word in field_name.lower() for word in ['date', 'time', 'created', 'updated', 'founded']) or any(word in desc_lower for word in ['date', 'time', 'when']):
                    self.register_field_schema(field_name, DataType.DATE, False, description)
                
                # Default to string
                else:
                    self.register_field_schema(field_name, DataType.STRING, False, description)
    
    @perf_monitor.time_async_function("enrich_single_lead")
    async def enrich_single_lead(self, session: aiohttp.ClientSession, row: pd.Series) -> Dict[str, Any]:
        """Enrich a single lead with comprehensive OpenTelemetry tracking"""
        async with telemetry.trace_async("sixtyfour.api.enrich_lead", {
            "lead.name": row.get('name', 'unknown'),
            "lead.company": row.get('company', 'unknown'),
            "struct.fields_count": len(self._build_struct()),
            "api.endpoint": f"{self.api_base_url}/enrich-lead"
        }) as span:
            
            url = f"{self.api_base_url}/enrich-lead"
            headers = telemetry.add_traceparent_to_headers({
                "x-api-key": self.api_key,
                "Content-Type": "application/json"
            })
            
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
            
            for attempt in range(max_retries + 1):
                attempt_start_time_ns = time.perf_counter_ns()
                
                try:
                    # Set timeout to 15 minutes as per API documentation
                    timeout = aiohttp.ClientTimeout(total=900)  # 15 minutes
                    
                    async with telemetry.trace_async("http.request", {
                        "http.method": "POST",
                        "http.url": url,
                        "http.retry_attempt": attempt + 1,
                        "http.max_retries": max_retries + 1
                    }) as http_span:
                        
                        async with session.post(url, json=payload, headers=headers, timeout=timeout) as response:
                            api_end_time_ns = time.perf_counter_ns()
                            api_duration_ms = (api_end_time_ns - attempt_start_time_ns) / 1_000_000
                            
                            # Track API performance
                            perf_monitor.timings.setdefault("sixtyfour_api", []).append(api_duration_ms)
                            
                            # Track REAL API performance for analysis
                            from app.performance_analysis import performance_analyzer
                            performance_analyzer.track_real_api_call(api_duration_ms, "actual_sixtyfour_api")
                            
                            # Add HTTP-specific attributes
                            http_span.set_attribute("http.status_code", response.status)
                            http_span.set_attribute("http.response_time_ms", api_duration_ms)
                            
                            if response.status == 200:
                                data = await response.json()
                                
                                # Log comprehensive performance metrics
                                telemetry.log_performance(
                                    operation="enrich_lead_api_success",
                                    duration_us=(api_end_time_ns - attempt_start_time_ns) / 1000,
                                    sixtyfour_duration_ms=api_duration_ms,
                                    additional_attrs={
                                        "lead_name": lead_info.get('name', 'unknown'),
                                        "attempt": attempt + 1,
                                        "response_size_bytes": len(str(data)),
                                        "struct_fields": len(struct),
                                        "api_endpoint": url
                                    }
                                )
                                
                                logger.info(f"API call completed in {api_duration_ms:.2f}ms")
                                logger.info(f"Gathered enriched data for {lead_info.get('name', 'unknown')}!")
                                logger.info(f'Datatype: {type(data)}')
                                return data
                                
                            elif response.status in [429, 502, 503, 504]:  # Retryable status codes
                                error_text = await response.text()
                                http_span.set_attribute("http.error", error_text)
                                
                                if attempt < max_retries:
                                    delay = min(base_delay * (2 ** attempt) + random.uniform(0, 1), max_delay)
                                    logger.warning(f"API error {response.status}, retrying in {delay:.2f}s (attempt {attempt + 1}/{max_retries + 1}): {error_text}")
                                    await asyncio.sleep(delay)
                                    continue
                                else:
                                    # Log final failure
                                    telemetry.log_performance(
                                        operation="enrich_lead_api_failed",
                                        duration_us=(api_end_time_ns - attempt_start_time_ns) / 1000,
                                        sixtyfour_duration_ms=api_duration_ms,
                                        additional_attrs={
                                            "lead_name": lead_info.get('name', 'unknown'),
                                            "final_attempt": attempt + 1,
                                            "error_status": response.status,
                                            "error_message": error_text
                                        }
                                    )
                                    return {"error": f"API error after {max_retries + 1} attempts: {response.status} - {error_text}"}
                            else:
                                error_text = await response.text()
                                http_span.set_attribute("http.error", error_text)
                                return {"error": f"API error: {response.status} - {error_text}"}
                                
                except asyncio.TimeoutError:
                    timeout_duration_ms = (time.perf_counter_ns() - attempt_start_time_ns) / 1_000_000
                    
                    if attempt < max_retries:
                        delay = min(base_delay * (2 ** attempt) + random.uniform(0, 1), max_delay)
                        logger.warning(f"Request timeout, retrying in {delay:.2f}s (attempt {attempt + 1}/{max_retries + 1})")
                        await asyncio.sleep(delay)
                        continue
                    else:
                        telemetry.log_performance(
                            operation="enrich_lead_api_timeout",
                            duration_us=(time.perf_counter_ns() - attempt_start_time_ns) / 1000,
                            sixtyfour_duration_ms=timeout_duration_ms,
                            additional_attrs={
                                "lead_name": lead_info.get('name', 'unknown'),
                                "final_attempt": attempt + 1,
                                "timeout_s": 900
                            }
                        )
                        return {"error": f"Request timeout after {max_retries + 1} attempts - enrich-lead endpoint can take up to 15 minutes"}
                        
                except aiohttp.ClientError as e:
                    error_duration_ms = (time.perf_counter_ns() - attempt_start_time_ns) / 1_000_000
                    
                    if attempt < max_retries:
                        delay = min(base_delay * (2 ** attempt) + random.uniform(0, 1), max_delay)
                        logger.warning(f"Client error, retrying in {delay:.2f}s (attempt {attempt + 1}/{max_retries + 1}): {str(e)}")
                        await asyncio.sleep(delay)
                        continue
                    else:
                        telemetry.log_performance(
                            operation="enrich_lead_api_client_error",
                            duration_us=(time.perf_counter_ns() - attempt_start_time_ns) / 1000,
                            sixtyfour_duration_ms=error_duration_ms,
                            additional_attrs={
                                "lead_name": lead_info.get('name', 'unknown'),
                                "final_attempt": attempt + 1,
                                "client_error": str(e)
                            }
                        )
                        return {"error": f"Client error after {max_retries + 1} attempts: {str(e)}"}
                        
                except Exception as e:
                    return {"error": str(e)}
            
            return {"error": "Unexpected error in retry logic"}
    
    @perf_monitor.time_async_function("code_processing")
    async def execute(self, df: pd.DataFrame) -> pd.DataFrame:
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
                    # Apply schema conversion to the entire result
                    converted_result = convert_enriched_data(result)
                    
                    # Extract structured_data from converted response
                    structured_data = converted_result.get("structured_data", {})
                    
                    # Log conversion summary for debugging
                    conversion_summary = {}
                    for key, value in structured_data.items():
                        original_type = type(result.get("structured_data", {}).get(key, "N/A")).__name__
                        converted_type = type(value).__name__
                        if original_type != converted_type:
                            conversion_summary[key] = f"{original_type} -> {converted_type}"
                    
                    if conversion_summary:
                        logger.info(f"Schema conversions for row {idx}: {conversion_summary}")
                    
                    # Add each field from structured_data to the dataframe with proper types
                    for key, value in structured_data.items():
                        if key not in result_df.columns:
                            result_df[key] = None
                        # Store value with proper data type, not forced to string
                        result_df.at[df.index[idx], key] = value if value is not None else None
                    
                    # Also store notes and confidence_score if available
                    if "notes" in converted_result:
                        if "enriched_notes" not in result_df.columns:
                            result_df["enriched_notes"] = None
                        result_df.at[df.index[idx], "enriched_notes"] = str(converted_result["notes"])
                    
                    if "confidence_score" in converted_result:
                        if "enriched_confidence_score" not in result_df.columns:
                            result_df["enriched_confidence_score"] = None
                        # Try to preserve numeric type for confidence scores
                        confidence_value = converted_result["confidence_score"]
                        try:
                            # If it's a string that looks like a number, convert it
                            if isinstance(confidence_value, str) and confidence_value.replace('.', '').isdigit():
                                confidence_value = float(confidence_value)
                        except (ValueError, AttributeError):
                            pass
                        result_df.at[df.index[idx], "enriched_confidence_score"] = confidence_value
                else:
                    # Store error in a column
                    if "enrich_error" not in result_df.columns:
                        result_df["enrich_error"] = None
                    result_df.at[df.index[idx], "enrich_error"] = str(result["error"])
        
        # Return the dataframe without forcing string conversion
        return result_df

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
        
        # Raise error if no struct provided
        raise ValueError("struct parameter is required for Enrich Company block")
    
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
        """
        Build lead_info from a dataframe row.
        Passes through all user-provided columns exactly as-is.
        Drops empty/NaN values.
        """
        lead = {}

        for col, val in row.items():
            if pd.notna(val):
                lead[col] = str(val)  # Convert to string for JSON serialization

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
                # Set timeout to 15 minutes as per API documentation
                timeout = aiohttp.ClientTimeout(total=900)  # 15 minutes
                async with session.post(url, json=payload, headers=headers, timeout=timeout) as response:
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
            except asyncio.TimeoutError:
                if attempt < max_retries:
                    delay = min(base_delay * (2 ** attempt) + random.uniform(0, 1), max_delay)
                    logger.warning(f"Request timeout, retrying in {delay:.2f}s (attempt {attempt + 1}/{max_retries + 1})")
                    await asyncio.sleep(delay)
                    continue
                else:
                    return {"error": f"Request timeout after {max_retries + 1} attempts - find-email endpoint can take up to 15 minutes"}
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
        
        # Return the dataframe without forcing string conversion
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

        try:
            logger.info(f'Filtering dataframe with condition: {condition}')

            # Safe evaluation environment
            SAFE_GLOBALS = {
                "__builtins__": {"len": len, "max": max, "min": min},  # Allow some builtins
                "pd": pd,            # allow pandas if needed
            }
            SAFE_LOCALS = {"df": df}

            # Evaluate the condition safely
            result = eval(condition, SAFE_GLOBALS, SAFE_LOCALS)

            # Handle boolean Series -> filter rows
            if isinstance(result, pd.Series) and result.dtype == bool:
                filtered_df = df[result]
                logger.info(f'Filtered! Kept {len(filtered_df)} out of {len(df)} rows.')
                return filtered_df
            else:
                raise ValueError("Expression must return a boolean Series or a DataFrame")
        
        except Exception as e:
            logger.error(f"Error evaluating filter condition: {str(e)}")
            logger.error(f"Condition was: {condition}")
            logger.error(f"DataFrame columns: {df.columns.tolist()}")
            # Add sample values for debugging if a column exists
            for col in df.columns:
                logger.error(f"Sample values for '{col}': {df[col].head().tolist()}")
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
            raise ValueError("No save path provided")
        else:
            resolved_path = get_data_path(file_path)

        logger.info(f"Saving dataframe. Resolved path: {resolved_path}\n Original path: {file_path}")

        # Ensure output directory exists
        os.makedirs(os.path.dirname(resolved_path) if os.path.dirname(resolved_path) else ".", exist_ok=True)
        
        # Save to CSV
        df.to_csv(resolved_path, index=False)
        
        # Return the dataframe unchanged (for chaining)
        logger.info('Saved!')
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
    elif block_type == BlockType.ENRICH_COMPANY:
        return EnrichCompanyBlock(parameters)
    else:
        raise ValueError(f"Block type {block_type} not implemented")

