"""Choose CV structure from a target, available evidence and vacancy instructions."""

STAGES = (
    "first-job",
    "student",
    "internship",
    "experienced",
    "career-change",
    "returner",
    "founder",
)
PROFESSIONS = {
    "operations": "Show scheduling, service delivery, staffing, process and outcomes.",
    "technology": "Connect relevant tools to dated work or projects and link public work where useful.",
    "education": "State the teaching or operations context, learner scope and verified credentials.",
    "healthcare": "Check registration and scope of practice; use anonymised examples.",
    "public-service": "Check for anonymisation, behaviours and a criteria-based supporting statement.",
    "law": "Check for required qualifications, practice area and writing samples.",
    "creative": "Link selected work and explain the brief, contribution and result.",
    "business": "Show decisions, stakeholders and commercial measures with their context.",
    "sales-service": "Show volume, service, targets and outcomes over a stated period.",
    "trades-logistics": "Show verified tickets, equipment, job environments and safe delivery.",
    "academic": "Prioritise research, education, teaching and scholarly outputs.",
    "other": "Lead with the evidence that best answers the job requirements.",
}
DELIVERABLES = ("cv", "academic-cv", "supporting-statement", "application-form", "portfolio")
EARLY_STAGES = {"first-job", "student", "internship"}


def choose_format(data):
    """Recommend structure and page policy without ranking or changing candidate facts."""
    if not isinstance(data, dict):
        raise ValueError("Format input must be a JSON object")
    stage = data.get("stage")
    profession = data.get("profession")
    if stage not in STAGES:
        raise ValueError(f"stage must be one of {', '.join(STAGES)}")
    if not isinstance(profession, str) or profession not in PROFESSIONS:
        raise ValueError(f"profession must be one of {', '.join(PROFESSIONS)}")
    deliverable = data.get("deliverable", "academic-cv" if profession == "academic" else "cv")
    if deliverable not in DELIVERABLES:
        raise ValueError(f"deliverable must be one of {', '.join(DELIVERABLES)}")
    for field in (
        "relevant_history",
        "relevant_projects",
        "relevant_activities",
        "recent_education",
        "spread_evidence",
    ):
        if field in data and type(data[field]) is not bool:
            raise ValueError(f"{field} must be true or false")
    limit = data.get("page_limit")
    if limit is not None and (type(limit) is not int or limit < 1):
        raise ValueError("page_limit must be a positive integer")
    history = data.get("relevant_history", False)
    projects = data.get("relevant_projects", False)
    education = data.get("recent_education", False)
    activities = data.get("relevant_activities", False)
    spread = data.get("spread_evidence", False)

    if deliverable == "academic-cv":
        layout = "academic"
        sections = ["Education", "Research", "Publications", "Teaching", "Grants and service"]
        reason = "The target calls for an academic record."
    elif deliverable in {"supporting-statement", "application-form"}:
        layout = "criteria-led"
        sections = ["Employer criteria in the requested order"]
        reason = "The employer requests evidence in a structured statement or form."
    elif deliverable == "portfolio":
        layout = "portfolio-led"
        sections = ["Selected work", "Experience", "Education"]
        reason = "Selected work is the primary submission."
    elif not history and (stage in EARLY_STAGES or not spread):
        layout = "reverse-chronological"
        available = [("Projects", projects), ("Activities and volunteering", activities)]
        education_section = ("Education", education)
        available.insert(0 if stage in EARLY_STAGES else len(available), education_section)
        sections = [label for label, present in available if present]
        if sections:
            sections.append("Other experience")
            reason = "Lead with the relevant evidence available from study, projects or activities."
        else:
            reason = (
                "Ask about coursework, responsibilities, projects and volunteering before drafting."
            )
    elif not history:
        layout = "skills-based"
        sections = ["Relevant skills with examples", "Dated experience", "Education"]
        reason = "Relevant examples span different contexts and need a short dated history."
    elif (profession == "technology" and projects) or stage in {
        "career-change",
        "returner",
        "founder",
    }:
        layout = "hybrid"
        sections = ["Relevant highlights", "Experience", "Projects", "Education"]
        reason = "A brief set of relevant highlights helps the reader interpret the dated history."
    else:
        layout = "reverse-chronological"
        sections = ["Experience", "Education", "Skills"]
        reason = "Dated work is the clearest starting point for this target."

    return {
        "deliverable": deliverable,
        "layout": layout,
        "sections_to_consider": sections,
        "reason": reason,
        "profession_focus": PROFESSIONS[profession],
        "employer_page_limit": limit,
        "preferred_pages": 1 if deliverable == "cv" else None,
        "stage_focus": {
            "returner": "Use only the break details the candidate chooses to disclose.",
            "founder": "Keep the actual title and show the candidate's own work and outcomes.",
            "career-change": "Translate the work into relevant terms while keeping its actual scope.",
        }.get(stage, "Use the strongest confirmed examples available."),
    }
