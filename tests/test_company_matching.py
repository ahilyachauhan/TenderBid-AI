from backend.company_matching import (
    parse_completed_projects,
    count_similar_recent_projects
)


completed_projects = """
Highway Project | Construction | 2024 | Construction of 20 km highway
Bridge Project | Construction | 2023 | Construction of major bridge
Metro Project | Infrastructure | 2022 | Metro infrastructure development
"""


print("PROJECTS:")
projects = parse_completed_projects(completed_projects)

for project in projects:
    print(project)


print("\nSIMILAR PROJECT CHECK:")

result = count_similar_recent_projects(
    completed_projects=completed_projects,
    required_count=2,
    required_domain="Construction",
    minimum_year=2021
)

print(result)