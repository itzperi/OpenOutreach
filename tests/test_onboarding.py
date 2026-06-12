import json
import pytest
from linkedin.onboarding import OnboardConfig

def test_onboard_config_from_json(tmp_path):
    config_data = {
        "linkedin_email": "test@example.com",
        "linkedin_password": "securepassword123",
        "campaign_name": "Test Campaign",
        "product_description": "We sell AI testing tools",
        "campaign_objective": "Connect with QAs",
        "booking_link": "https://cal.com/test",
        "seed_urls": "https://linkedin.com/in/test1",
        "llm_provider": "openai",
        "llm_api_key": "sk-123",
        "ai_model": "gpt-4o",
        "newsletter": False,
        "connect_daily_limit": 50,
        "follow_up_daily_limit": 100,
        "legal_acceptance": True,
        "extra_field_should_be_ignored": "ignored_value"
    }
    
    config_file = tmp_path / "onboard_config.json"
    config_file.write_text(json.dumps(config_data), encoding="utf-8")
    
    config = OnboardConfig.from_json(str(config_file))
    
    assert config.linkedin_email == "test@example.com"
    assert config.linkedin_password == "securepassword123"
    assert config.campaign_name == "Test Campaign"
    assert config.product_description == "We sell AI testing tools"
    assert config.campaign_objective == "Connect with QAs"
    assert config.booking_link == "https://cal.com/test"
    assert config.seed_urls == "https://linkedin.com/in/test1"
    assert config.llm_provider == "openai"
    assert config.llm_api_key == "sk-123"
    assert config.ai_model == "gpt-4o"
    assert config.newsletter is False
    assert config.connect_daily_limit == 50
    assert config.follow_up_daily_limit == 100
    assert config.legal_acceptance is True
