import pytest
import pandas as pd
from app.blocks import (
    EnrichLeadBlock, 
    EnrichCompanyBlock, 
    FindEmailBlock, 
    FilterBlock,
    BlockType
)

class TestRequiredParameters:
    """Test that blocks raise errors when required parameters are missing"""
    
    def test_enrich_lead_block_missing_struct(self):
        """Test EnrichLeadBlock raises error when struct is missing"""
        with pytest.raises(ValueError, match="struct parameter is required for Enrich Lead block"):
            EnrichLeadBlock({})
        
        with pytest.raises(ValueError, match="struct parameter is required for Enrich Lead block"):
            EnrichLeadBlock({"struct": {}})
        
        with pytest.raises(ValueError, match="struct parameter is required for Enrich Lead block"):
            EnrichLeadBlock({"struct": ""})
    
    def test_enrich_lead_block_valid_struct(self):
        """Test EnrichLeadBlock works with valid struct"""
        # Should not raise
        block = EnrichLeadBlock({"struct": {"name": "Full name", "email": "Email"}})
        assert block.struct == {"name": "Full name", "email": "Email"}
    
    def test_enrich_company_block_missing_struct(self):
        """Test EnrichCompanyBlock raises error when struct is missing"""
        with pytest.raises(ValueError, match="struct parameter is required for Enrich Company block"):
            EnrichCompanyBlock({})
        
        with pytest.raises(ValueError, match="struct parameter is required for Enrich Company block"):
            EnrichCompanyBlock({"struct": {}})
    
    def test_enrich_company_block_valid_struct(self):
        """Test EnrichCompanyBlock works with valid struct"""
        # Should not raise
        block = EnrichCompanyBlock({"struct": {"instagram_url": "Instagram URL"}})
        assert block.struct == {"instagram_url": "Instagram URL"}
    
    def test_find_email_block_valid_mode(self):
        """Test FindEmailBlock works with valid mode"""
        # Should not raise
        block = FindEmailBlock({"mode": "PROFESSIONAL"})
        assert block.mode == "PROFESSIONAL"
        
        block = FindEmailBlock({"mode": "PERSONAL"})
        assert block.mode == "PERSONAL"
    
    @pytest.mark.asyncio
    async def test_filter_block_missing_condition(self):
        """Test FilterBlock raises error when condition is missing"""
        block = FilterBlock({})
        sample_df = pd.DataFrame({"name": ["John", "Jane"], "value": [1, 2]})
        
        with pytest.raises(ValueError, match="condition parameter is required for Filter block"):
            await block.execute(sample_df)
        
        block = FilterBlock({"condition": ""})
        with pytest.raises(ValueError, match="condition parameter is required for Filter block"):
            await block.execute(sample_df)
    
    @pytest.mark.asyncio
    async def test_filter_block_valid_condition(self):
        """Test FilterBlock works with valid condition"""
        block = FilterBlock({"condition": "df['value'] > 1"})
        sample_df = pd.DataFrame({"name": ["John", "Jane"], "value": [1, 2]})
        
        # Should not raise
        result = await block.execute(sample_df)
        assert len(result) == 1
        assert result.iloc[0]["name"] == "Jane"

if __name__ == "__main__":
    pytest.main([__file__, "-v"])
