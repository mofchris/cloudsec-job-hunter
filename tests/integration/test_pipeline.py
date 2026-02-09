from filters.normalizer import normalize_job, deduplicate


def test_full_normalize_pipeline(sample_raw_jobs):
    normalized = [normalize_job(job, "test") for job in sample_raw_jobs]
    assert len(normalized) == 3
    for job in normalized:
        assert job["id"] and len(job["id"]) == 16
        assert job["title"]
        assert job["company"] != ""
        assert job["source"] == "test"


def test_normalize_then_dedup():
    raw = [
        {"title": "Cloud Security", "company": "Shell", "location": "TX",
         "description": "Short desc", "url": "u1"},
        {"title": "Cloud Security", "company": "Shell", "location": "TX",
         "description": "A much longer and better description", "url": "u2"},
        {"title": "Network Engineer", "company": "BP", "location": "London",
         "description": "Different role", "url": "u3"},
    ]
    normalized = [normalize_job(j, "test") for j in raw]
    deduped = deduplicate(normalized)
    assert len(deduped) == 2  # Two unique jobs
