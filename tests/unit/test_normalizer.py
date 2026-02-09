from filters.normalizer import (
    clean_text,
    normalize_company,
    normalize_location,
    parse_date,
    parse_salary,
    infer_job_type,
    infer_experience_level,
    generate_job_id,
    normalize_job,
)


# --- clean_text ---

def test_clean_text_strips_html():
    assert clean_text("<p>Hello <b>world</b></p>") == "Hello world"


def test_clean_text_collapses_whitespace():
    assert clean_text("Cloud  Security   Engineer") == "Cloud Security Engineer"


def test_clean_text_decodes_entities():
    # &lt;Corp&gt; becomes <Corp> after unescape, then stripped as HTML tag
    assert clean_text("AT&amp;T &lt;Corp&gt;") == "AT&T"
    assert clean_text("Ben &amp; Jerry's") == "Ben & Jerry's"


def test_clean_text_handles_none():
    assert clean_text("") == ""
    assert clean_text(None) == ""


# --- normalize_company ---

def test_normalize_company_strips_suffix():
    assert normalize_company("Goldman Sachs, Inc.") == "Goldman Sachs"


def test_normalize_company_fixes_allcaps():
    assert normalize_company("SHELL") == "Shell"


def test_normalize_company_special_cases():
    assert normalize_company("bp") == "BP"
    assert normalize_company("hsbc") == "HSBC"


def test_normalize_company_empty():
    assert normalize_company("") == "Unknown"


# --- parse_date ---

def test_parse_date_iso():
    result = parse_date("2026-02-07")
    assert result is not None
    assert result.year == 2026 and result.month == 2 and result.day == 7


def test_parse_date_iso_with_time():
    result = parse_date("2026-02-07T10:30:00Z")
    assert result is not None
    assert result.day == 7


def test_parse_date_relative():
    result = parse_date("today")
    assert result is not None


def test_parse_date_invalid():
    assert parse_date("not a date") is None
    assert parse_date("") is None


# --- parse_salary ---

def test_parse_salary_integers():
    assert parse_salary(140000, 180000) == (140000, 180000)


def test_parse_salary_raw_string():
    result = parse_salary(salary_raw="$150,000 - $190,000/year")
    assert result == (150000, 190000)


def test_parse_salary_none():
    assert parse_salary(None, None, None) == (None, None)


# --- normalize_location ---

def test_normalize_location_remote():
    assert normalize_location("Remote") == "Remote"
    assert normalize_location("Remote (US)") == "Remote - US"
    assert normalize_location("Work from home") == "Remote"


def test_normalize_location_state_abbreviation():
    assert normalize_location("Atlanta, Georgia") == "Atlanta, GA"


def test_normalize_location_empty():
    assert normalize_location("") == "Unknown"


# --- infer_job_type ---

def test_infer_remote():
    assert infer_job_type("Remote Cloud Engineer", "") == "remote"


def test_infer_contract():
    assert infer_job_type("Security Analyst", "This is a contract position") == "contract"


def test_infer_none():
    assert infer_job_type("Engineer", "a role") is None


# --- infer_experience_level ---

def test_infer_senior():
    assert infer_experience_level("Senior Cloud Security Engineer") == "senior"


def test_infer_junior():
    assert infer_experience_level("Junior Security Analyst") == "junior"


def test_infer_mid():
    assert infer_experience_level("Cloud Security Engineer") == "mid"


def test_infer_lead():
    assert infer_experience_level("Lead Security Architect") == "lead"


# --- generate_job_id ---

def test_job_id_deterministic():
    id1 = generate_job_id("Cloud Security", "Shell", "Houston")
    id2 = generate_job_id("Cloud Security", "Shell", "Houston")
    assert id1 == id2
    assert len(id1) == 16


def test_job_id_different_for_different_jobs():
    id1 = generate_job_id("Cloud Security", "Shell", "Houston")
    id2 = generate_job_id("Network Engineer", "BP", "London")
    assert id1 != id2


# --- normalize_job ---

def test_normalize_job_produces_all_fields():
    result = normalize_job(
        {"title": "<b>Cloud</b> Security", "company": "SHELL", "url": "https://x.com"},
        "test",
    )
    assert result["id"] and len(result["id"]) == 16
    assert result["title"] == "Cloud Security"
    assert result["company"] == "Shell"
    assert result["source"] == "test"
    assert "industry_tag" in result
    assert "relevance_score" in result
