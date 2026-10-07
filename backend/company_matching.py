import re


def parse_completed_projects(completed_projects: str):
    """
    Convert the company's completed-project text
    into a structured list.
    
    Expected format:
    Project Name | Domain | Completion Year | Description
    """

    projects = []

    if not completed_projects:
        return projects

    lines = completed_projects.split("\n")

    for line in lines:

        line = line.strip()

        if not line:
            continue

        parts = [
            part.strip()
            for part in line.split("|")
        ]

        if len(parts) < 4:
            continue

        project_name = parts[0]
        domain = parts[1]
        completion_year = parts[2]
        description = parts[3]

        year_match = re.search(
            r"(20\d{2})",
            completion_year
        )

        year = (
            int(year_match.group(1))
            if year_match
            else None
        )

        projects.append({
            "project_name": project_name,
            "domain": domain,
            "completion_year": year,
            "description": description
        })

    return projects


def count_similar_recent_projects(
    completed_projects: str,
    required_count: int,
    required_domain: str | None = None,
    minimum_year: int | None = None
):
    """
    Count projects that satisfy the basic
    similarity and recency conditions.
    """

    projects = parse_completed_projects(
        completed_projects
    )

    matching_projects = []

    for project in projects:

        # Domain check
        if required_domain:

            if required_domain.lower() not in (
                project["domain"] or ""
            ).lower():
                continue

        # Year check
        if minimum_year:

            if (
                project["completion_year"] is None
                or project["completion_year"] < minimum_year
            ):
                continue

        matching_projects.append(project)

    count = len(matching_projects)

    return {
        "required_projects": required_count,
        "matching_projects": count,
        "match": count >= required_count,
        "projects": matching_projects
    }