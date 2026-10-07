from agents.requirement_agent import extract_requirements


pages = [
    {
        "page_number": 1,
        "text": """
        The bidder must have at least 5 years of experience
        in construction projects.

        The bidder must have completed at least three similar
        projects during the last five years.

        The project must be completed within 12 months.
        """
    }
]


requirements = extract_requirements(pages)

for requirement in requirements:
    print(requirement.model_dump())