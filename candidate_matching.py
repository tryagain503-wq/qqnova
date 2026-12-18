def calculate_match(candidate, job_requirements):
    candidate_text = " ".join(str(candidate.get(field, "")) for field in ("education", "experience", "skills")).lower()
    required_skills = [skill.strip().lower() for skill in job_requirements.get("required_skills", []) if skill.strip()]
    preferred_skills = [skill.strip().lower() for skill in job_requirements.get("preferred_skills", []) if skill.strip()]

    required_score = sum(skill in candidate_text for skill in required_skills)
    preferred_score = sum(skill in candidate_text for skill in preferred_skills)
    denominator = len(required_skills) + len(preferred_skills)
    percentage = 0 if denominator == 0 else round(((required_score + preferred_score) / denominator) * 100)

    return {
        "match_percentage": percentage,
        "required_skills_matched": required_score,
        "required_skills_total": len(required_skills),
        "preferred_skills_matched": preferred_score,
        "preferred_skills_total": len(preferred_skills),
    }
