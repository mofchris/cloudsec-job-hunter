from filters.normalizer import deduplicate, normalize_job


def test_dedup_removes_exact_duplicates():
    j1 = normalize_job(
        {"title": "Cloud Security", "company": "Shell", "location": "TX",
         "description": "Short", "url": "u1"}, "adzuna"
    )
    j2 = normalize_job(
        {"title": "Cloud Security", "company": "Shell", "location": "TX",
         "description": "Short", "url": "u2"}, "remoteok"
    )
    result = deduplicate([j1, j2])
    assert len(result) == 1


def test_dedup_keeps_longest_description():
    j1 = normalize_job(
        {"title": "Cloud Security", "company": "Shell", "location": "TX",
         "description": "Short", "url": "u1"}, "adzuna"
    )
    j2 = normalize_job(
        {"title": "Cloud Security", "company": "Shell", "location": "TX",
         "description": "Much longer description with more detail about the role", "url": "u2"},
        "jooble",
    )
    result = deduplicate([j1, j2])
    assert len(result) == 1
    assert "longer" in result[0]["description"]


def test_dedup_keeps_unique_jobs():
    j1 = normalize_job(
        {"title": "Cloud Security", "company": "Shell", "url": "u1"}, "adzuna"
    )
    j2 = normalize_job(
        {"title": "Network Engineer", "company": "BP", "url": "u2"}, "adzuna"
    )
    result = deduplicate([j1, j2])
    assert len(result) == 2


def test_dedup_empty_list():
    assert deduplicate([]) == []
