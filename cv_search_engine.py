import re
import pandas as pd


def search_candidates(records, query="", skills=None):
    skills = skills or []
    query_terms = [term.lower() for term in re.findall(r"[\w+.#-]+", query)]
    results = []

    for record in records:
        searchable = " ".join(
            str(record.get(field, ""))
            for field in ("name", "education", "experience", "skills", "candidate_id", "cv_path")
        ).lower()
        keyword_hits = sum(1 for term in query_terms if term in searchable)
        skill_hits = sum(1 for skill in skills if str(skill).lower() in searchable)
        results.append({**record, "keyword_score": keyword_hits, "skill_score": skill_hits})

    results.sort(key=lambda row: (row["skill_score"] + row["keyword_score"], row["keyword_score"]), reverse=True)
    return pd.DataFrame(results)
