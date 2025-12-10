"""
Data schema handling for workflow blocks.
Provides type conversion and validation for enriched data fields.
"""

import logging
from typing import Dict, Any, Optional, Union, List
from enum import Enum
import re
import pandas as pd

logger = logging.getLogger(__name__)

class DataType(str, Enum):
    """Supported data types for field conversion"""
    STRING = "string"
    INTEGER = "integer"
    FLOAT = "float"
    BOOLEAN = "boolean"
    DATE = "date"
    EMAIL = "email"
    PHONE = "phone"
    URL = "url"
    JSON = "json"

class FieldSchema:
    """Schema definition for a single field"""
    
    def __init__(self, field_name: str, data_type: DataType, required: bool = False, 
                 description: Optional[str] = None, validation_rules: Optional[Dict[str, Any]] = None):
        self.field_name = field_name
        self.data_type = data_type
        self.required = required
        self.description = description
        self.validation_rules = validation_rules or {}
    
    def convert_value(self, value: Any) -> Any:
        """Convert a value to the appropriate data type with error handling"""
        if value is None or value == "":
            return None
        
        try:
            if self.data_type == DataType.STRING:
                return str(value)
            
            elif self.data_type == DataType.INTEGER:
                # Handle various integer formats
                if isinstance(value, (int, float)):
                    return int(value)
                if isinstance(value, str):
                    # Remove commas and currency symbols
                    cleaned = re.sub(r'[,$]', '', value.strip())
                    # Handle age-like patterns (e.g., "25 years", "age 25")
                    age_match = re.search(r'(\d+)', cleaned)
                    if age_match:
                        return int(age_match.group(1))
                    return int(cleaned)
                raise ValueError(f"Cannot convert {value} to integer")
            
            elif self.data_type == DataType.FLOAT:
                # Handle various float formats
                if isinstance(value, (int, float)):
                    return float(value)
                if isinstance(value, str):
                    cleaned = re.sub(r'[,$]', '', value.strip())
                    return float(cleaned)
                raise ValueError(f"Cannot convert {value} to float")
            
            elif self.data_type == DataType.BOOLEAN:
                # Handle various boolean representations
                if isinstance(value, bool):
                    return value
                if isinstance(value, str):
                    val_lower = value.lower().strip()
                    if val_lower in ['true', 'yes', '1', 'on', 'active', 'enabled']:
                        return True
                    elif val_lower in ['false', 'no', '0', 'off', 'inactive', 'disabled']:
                        return False
                    else:
                        # Try to interpret as integer
                        try:
                            return bool(int(val_lower))
                        except ValueError:
                            return None
                if isinstance(value, (int, float)):
                    return bool(value)
                raise ValueError(f"Cannot convert {value} to boolean")
            
            elif self.data_type == DataType.DATE:
                # Handle various date formats
                if isinstance(value, str):
                    # Common date patterns
                    patterns = [
                        r'\d{4}-\d{2}-\d{2}',  # YYYY-MM-DD
                        r'\d{2}/\d{2}/\d{4}',  # MM/DD/YYYY
                        r'\d{2}-\d{2}-\d{4}',  # MM-DD-YYYY
                    ]
                    for pattern in patterns:
                        if re.search(pattern, value):
                            return value  # Keep as string for now, could parse to datetime
                    return value  # Return as-is if no pattern matches
                return str(value)
            
            elif self.data_type == DataType.EMAIL:
                # Basic email validation and normalization
                if isinstance(value, str):
                    email = value.strip().lower()
                    # Basic email pattern
                    if re.match(r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$', email):
                        return email
                    # If it looks like it might contain an email, extract it
                    email_match = re.search(r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}', value)
                    if email_match:
                        return email_match.group(0).lower()
                return None
            
            elif self.data_type == DataType.PHONE:
                # Phone number normalization
                if isinstance(value, str):
                    # Remove all non-digit characters
                    digits = re.sub(r'[^\d]', '', value)
                    # Keep country code if present
                    if len(digits) >= 10:
                        return digits
                return None
            
            elif self.data_type == DataType.URL:
                # URL validation and normalization
                if isinstance(value, str):
                    url = value.strip()
                    if not url.startswith(('http://', 'https://')):
                        url = 'https://' + url
                    # Basic URL pattern
                    if re.match(r'^https?://[^\s/$.?#].[^\s]*$', url):
                        return url
                return None
            
            elif self.data_type == DataType.JSON:
                # JSON parsing
                if isinstance(value, str):
                    try:
                        import json
                        return json.loads(value)
                    except json.JSONDecodeError:
                        return value  # Return as string if not valid JSON
                return value
            
            else:
                return str(value)
                
        except Exception as e:
            logger.warning(f"Failed to convert field '{self.field_name}' value {value} to {self.data_type}: {str(e)}")
            # Return original value if conversion fails
            return value

class SchemaRegistry:
    """Registry for field schemas"""
    
    def __init__(self):
        self.schemas: Dict[str, FieldSchema] = {}
        self._register_default_schemas()
    
    def _register_default_schemas(self):
        """Register common field schemas based on naming patterns"""
        
        # Age-related fields
        age_patterns = ['age', 'years_old', 'age_range', 'estimated_age']
        for pattern in age_patterns:
            self.register_schema(pattern, DataType.INTEGER, False, "Person's age in years")
        
        # Email fields
        email_patterns = ['email', 'email_address', 'work_email', 'personal_email', 'contact_email']
        for pattern in email_patterns:
            self.register_schema(pattern, DataType.EMAIL, False, "Email address")
        
        # Phone fields
        phone_patterns = ['phone', 'phone_number', 'mobile', 'cell', 'telephone', 'contact_phone']
        for pattern in phone_patterns:
            self.register_schema(pattern, DataType.PHONE, False, "Phone number")
        
        # URL fields
        url_patterns = ['url', 'website', 'linkedin', 'twitter', 'facebook', 'instagram', 'social_url']
        for pattern in url_patterns:
            self.register_schema(pattern, DataType.URL, False, "URL or social media profile")
        
        # Count/number fields
        count_patterns = ['count', 'number', 'quantity', 'total', 'amount', 'employees', 'revenue']
        for pattern in count_patterns:
            self.register_schema(pattern, DataType.INTEGER, False, "Numeric count or amount")
        
        # Boolean fields
        bool_patterns = ['active', 'verified', 'confirmed', 'enabled', 'disabled', 'public', 'private']
        for pattern in bool_patterns:
            self.register_schema(pattern, DataType.BOOLEAN, False, "Boolean flag")
        
        # Date fields
        date_patterns = ['date', 'created', 'updated', 'founded', 'birth_date', 'start_date', 'end_date']
        for pattern in date_patterns:
            self.register_schema(pattern, DataType.DATE, False, "Date information")
    
    def register_schema(self, field_name: str, data_type: DataType, required: bool = False, 
                       description: Optional[str] = None, validation_rules: Optional[Dict[str, Any]] = None):
        """Register a schema for a field"""
        self.schemas[field_name.lower()] = FieldSchema(field_name, data_type, required, description, validation_rules)
    
    def get_schema(self, field_name: str) -> Optional[FieldSchema]:
        """Get schema for a field, trying various naming patterns"""
        field_name_lower = field_name.lower()
        
        # Direct match
        if field_name_lower in self.schemas:
            return self.schemas[field_name_lower]
        
        # Pattern matching - check if field name contains known patterns
        for schema_name, schema in self.schemas.items():
            if schema_name in field_name_lower or field_name_lower in schema_name:
                return schema
        
        # Try to infer type from field name
        return self._infer_schema_from_name(field_name)
    
    def _infer_schema_from_name(self, field_name: str) -> Optional[FieldSchema]:
        """Try to infer data type from field name patterns"""
        field_name_lower = field_name.lower()
        
        # Age patterns
        if any(word in field_name_lower for word in ['age', 'years', 'old']):
            return FieldSchema(field_name, DataType.INTEGER, False, "Inferred age field")
        
        # Email patterns
        if 'email' in field_name_lower:
            return FieldSchema(field_name, DataType.EMAIL, False, "Inferred email field")
        
        # Phone patterns
        if any(word in field_name_lower for word in ['phone', 'mobile', 'cell']):
            return FieldSchema(field_name, DataType.PHONE, False, "Inferred phone field")
        
        # URL patterns
        if any(word in field_name_lower for word in ['url', 'website', 'linkedin', 'twitter']):
            return FieldSchema(field_name, DataType.URL, False, "Inferred URL field")
        
        # Count/number patterns
        if any(word in field_name_lower for word in ['count', 'number', 'total', 'employees']):
            return FieldSchema(field_name, DataType.INTEGER, False, "Inferred numeric field")
        
        # Boolean patterns
        if any(word in field_name_lower for word in ['active', 'verified', 'confirmed']):
            return FieldSchema(field_name, DataType.BOOLEAN, False, "Inferred boolean field")
        
        # Default to string
        return FieldSchema(field_name, DataType.STRING, False, "Default string field")
    
    def convert_row(self, row_data: Dict[str, Any]) -> Dict[str, Any]:
        """Convert all values in a row according to their schemas"""
        converted_row = {}
        conversion_errors = []
        
        for field_name, value in row_data.items():
            schema = self.get_schema(field_name)
            if schema:
                try:
                    converted_value = schema.convert_value(value)
                    converted_row[field_name] = converted_value
                except Exception as e:
                    conversion_errors.append(f"Field '{field_name}': {str(e)}")
                    converted_row[field_name] = value  # Keep original value on error
            else:
                converted_row[field_name] = value  # No schema, keep as-is
        
        if conversion_errors:
            logger.warning(f"Conversion errors for row: {'; '.join(conversion_errors)}")
        
        return converted_row

# Global schema registry instance
schema_registry = SchemaRegistry()

def convert_enriched_data(data: Dict[str, Any]) -> Dict[str, Any]:
    """
    Convert enriched data using schema registry.
    This is the main function to be used by EnrichLeadBlock.
    """
    if not isinstance(data, dict):
        return data
    
    # Create a copy to avoid modifying the original
    converted_data = data.copy()
    
    # Handle structured_data from API response
    if 'structured_data' in converted_data and isinstance(converted_data['structured_data'], dict):
        converted_structured = schema_registry.convert_row(converted_data['structured_data'])
        converted_data['structured_data'] = converted_structured
    
    # Also convert top-level fields (excluding structured_data to avoid double conversion)
    other_fields = {k: v for k, v in converted_data.items() if k != 'structured_data'}
    if other_fields:
        converted_other = schema_registry.convert_row(other_fields)
        converted_data.update(converted_other)
    
    return converted_data

def register_custom_schema(field_name: str, data_type: DataType, required: bool = False, 
                          description: Optional[str] = None, validation_rules: Optional[Dict[str, Any]] = None):
    """
    Register a custom schema for a field.
    This can be called by users to define custom field types.
    """
    schema_registry.register_schema(field_name, data_type, required, description, validation_rules)
