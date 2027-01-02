"""Which E2E files share the servers of one worker.

The groups take about the same time. ``tools/tests.py`` starts one worker for
each when it runs this tier alone.
"""

# A file without an entry joins this one.
FIRST_GROUP = "e2e-changes"
GROUPS = {
    "test_search.py": "e2e-search",
    "test_search_conditions.py": "e2e-search",
    "test_search_language.py": "e2e-documents",
    "test_show_and_download.py": "e2e-documents",
    "test_show_sparse_text.py": "e2e-documents",
    "test_upload.py": "e2e-documents",
}
