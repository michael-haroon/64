# Schema System for Workflow Blocks

This document explains the schema system implemented for workflow blocks to handle proper data type conversion from CSV files and API responses.

## Overview

The schema system automatically converts string values to appropriate data types based on field names and descriptions. This solves the problem where fields like "age" would remain strings even when they should be integers.

## Supported Blocks

### 1. ReadCSVBlock
- **Automatic Detection**: Uses column name patterns to infer data types
- **Manual Configuration**: Optional `column_schemas` parameter for explicit type definitions
- **Standardization**: Converts CSV data at the source for consistent downstream processing

### 2. EnrichLeadBlock  
- **API Response Conversion**: Converts Sixtyfour API responses to proper data types
- **Struct-Based Detection**: Uses field descriptions in `struct` parameter to infer types
- **Custom Registration**: Manual schema registration for specific fields

## Features

### Automatic Schema Registration
- Based on field names and descriptions
- Supports common field patterns (age, email, phone, URL, numbers, booleans, dates)
- Falls back to string type for unknown fields

### Supported Data Types
- **string**: Text values
- **integer**: Whole numbers (handles formats like "25 years", "$75,000")
- **float**: Decimal numbers (handles scores, percentages)
- **boolean**: True/false values (handles "yes"/"no", "1"/"0", etc.)
- **date**: Date strings (various formats)
- **email**: Email addresses with validation and normalization
- **phone**: Phone numbers with digit extraction
- **url**: URLs with protocol normalization
- **json**: JSON string parsing

### Error Handling
- Graceful fallback to original value if conversion fails
- Warning logs for failed conversions
- Returns `None` for invalid emails/phones instead of keeping invalid strings

## Usage

### ReadCSVBlock - Automatic Detection
```python
from app.blocks import ReadCSVBlock

# Automatic detection based on column names
block = ReadCSVBlock({
    'file_path': 'data.csv'
})

result_df = await block.execute()
```

### ReadCSVBlock - Manual Configuration
```python
from app.blocks import ReadCSVBlock

# Explicit column schemas
column_schemas = {
    'age': {
        'data_type': 'integer',
        'description': 'Person age in years'
    },
    'email': {
        'data_type': 'email', 
        'description': 'Email address'
    },
    'salary': {
        'data_type': 'integer',
        'description': 'Annual salary in USD'
    }
}

block = ReadCSVBlock({
    'file_path': 'data.csv',
    'column_schemas': column_schemas
})

result_df = await block.execute()
```

### EnrichLeadBlock - Automatic Detection
```python
from app.blocks import EnrichLeadBlock

# Define struct with field descriptions
struct = {
    'age': 'The person\'s age in years',
    'email': 'The person\'s email address', 
    'phone': 'The person\'s phone number',
    'salary': 'Annual salary in USD',
    'is_active': 'Whether the person is currently active'
}

# Create block - schemas are registered automatically
block = EnrichLeadBlock({
    'struct': struct
})

# Execute block - data is converted automatically
result_df = await block.execute(input_df)
```

### Custom Schema Registration
```python
# For ReadCSVBlock
block.register_column_schema(
    column_name='custom_score',
    data_type='float',
    description='Custom confidence score'
)

# For EnrichLeadBlock  
block.register_field_schema(
    field_name='custom_score',
    data_type='float',
    description='Custom confidence score'
)
```

## Conversion Examples

| Input | Field Type | Output |
|-------|------------|--------|
| "25 years old" | age (integer) | 25 |
| "$75,000" | salary (integer) | 75000 |
| "YES" | is_active (boolean) | True |
| "JOHN@EXAMPLE.COM" | email (email) | "john@example.com" |
| "(555) 123-4567" | phone (phone) | "5551234567" |
| "linkedin.com/in/johndoe" | linkedin_url (url) | "https://linkedin.com/in/johndoe" |
| "0.92" | confidence_score (float) | 0.92 |

## Implementation Details

### Files Added/Modified
- `app/schemas.py`: New schema system implementation
- `app/blocks.py`: Updated ReadCSVBlock and EnrichLeadBlock to use schema conversion
- `app/main.py`: Updated API schema definitions

### Key Functions
- `convert_enriched_data()`: Main conversion function used by EnrichLeadBlock
- `SchemaRegistry`: Manages field schemas and conversions
- `FieldSchema.convert_value()`: Handles individual field conversions
- `ReadCSVBlock._apply_column_schemas()`: Applies schema conversion to CSV data

### Logging
The system logs:
- Schema registrations
- Conversion summaries (what types changed)
- Failed conversion attempts

## Benefits

1. **Data Consistency**: Standardized data types throughout the workflow
2. **Proper Operations**: Enables correct filtering, calculations, and comparisons
3. **Error Resilience**: Invalid conversions don't break the workflow
4. **Automatic Detection**: No manual configuration needed for common fields
5. **Backward Compatible**: Existing workflows continue to work
6. **Source Standardization**: Data is properly typed from the moment it's read

## Workflow Benefits

### Before Schema System
```
CSV: age="25", salary="$75,000", active="YES"
↓
Enrich: age="25 years old", confidence="0.92"
↓
Filter: df['age'] > 30  # TypeError: can't compare str and int
```

### After Schema System
```
CSV: age=25, salary=75000, active=True
↓
Enrich: age=25, confidence=0.92
↓
Filter: df['age'] > 30  # Works correctly!
```

## Example Data Operations

With proper data types, you can now:
- **Numeric filtering**: `df[df['age'] > 25]`
- **Calculations**: `df['salary'].mean()`
- **Boolean operations**: `df[df['is_active'] == True]`
- **Range filtering**: `df[(df['confidence'] > 0.8) & (df['salary'] > 50000)]`

This ensures that all downstream operations work correctly with properly typed data from the very beginning of the workflow.
