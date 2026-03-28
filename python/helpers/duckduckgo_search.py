# from langchain_community.utilities import DuckDuckGoSearchAPIWrapper

# def search(query: str, results = 5, region = "wt-wt", time="y") -> str:
#     # Create an instance with custom parameters
#     api = DuckDuckGoSearchAPIWrapper(
#         region=region,  # Set the region for search results
#         safesearch="off",  # Set safesearch level (options: strict, moderate, off)
#         time=time,  # Set time range (options: d, w, m, y)
#         max_results=results  # Set maximum number of results to return
#     )
#     # Perform a search
#     result = api.run(query)
#     return result

import time as _time
from duckduckgo_search import DDGS

# Reuse a single DDGS instance to avoid recreating sessions
_ddgs_instance = None
_last_search_time = 0.0
_MIN_SEARCH_INTERVAL = 2.0  # seconds between API calls

def search(query: str, results = 5, region = "wt-wt", time="y") -> list[str]:
    global _ddgs_instance, _last_search_time

    # Rate-limit: wait if called too soon after the last search
    elapsed = _time.time() - _last_search_time
    if elapsed < _MIN_SEARCH_INTERVAL:
        _time.sleep(_MIN_SEARCH_INTERVAL - elapsed)

    if _ddgs_instance is None:
        _ddgs_instance = DDGS()

    src = _ddgs_instance.text(
        query,
        region=region,
        safesearch="off",
        timelimit=time,
        max_results=results
    )
    _last_search_time = _time.time()

    results = []
    for s in src:
        results.append(str(s))
    return results