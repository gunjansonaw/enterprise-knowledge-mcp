"""Teams, employees, services and dependencies: BACKLOG.md Appendix A and the personas in
docs/permission-model.md."""

from clearance.knowledge.models import (
    Employee,
    Role,
    Service,
    ServiceDependency,
    Team,
    Visibility,
)
from clearance.knowledge.seed.world import World

# (id, name, manager)
TEAMS = [
    ("payments", "Payments", "eng-manager"),
    ("platform", "Platform", "eng-manager"),
    ("data", "Data", "data-manager"),
    ("security", "Security", "security-lead"),
    ("eng-leadership", "Engineering Leadership", "cto"),
]

# (id, name, title, team, role, location). The first four are the demo personas.
NAMED_EMPLOYEES = [
    (
        "payments-engineer",
        "Ravi Menon",
        "Senior Software Engineer",
        "payments",
        Role.ENGINEER,
        "Bengaluru",
    ),
    (
        "platform-engineer",
        "Elena Petrova",
        "Site Reliability Engineer",
        "platform",
        Role.ENGINEER,
        "Berlin",
    ),
    (
        "eng-manager",
        "Daniel Okafor",
        "Engineering Manager, Payments and Platform",
        "eng-leadership",
        Role.MANAGER,
        "London",
    ),
    ("contractor", "Sam Rivera", "Contract QA Engineer", "payments", Role.VIEWER, "Remote"),
    ("data-manager", "Hana Sato", "Engineering Manager, Data", "data", Role.MANAGER, "Toronto"),
    ("security-lead", "Marcus Webb", "Head of Security", "security", Role.MANAGER, "Austin"),
    ("cto", "Grace Liu", "Chief Technology Officer", "eng-leadership", Role.ADMIN, "London"),
]

# 13 generated engineers bring the total to 20.
GENERATED_ENGINEERS = {"payments": 4, "platform": 4, "data": 3, "security": 2}

TITLES = {
    "payments": ["Software Engineer", "Senior Software Engineer", "Staff Engineer"],
    "platform": ["Platform Engineer", "Senior Platform Engineer", "Site Reliability Engineer"],
    "data": ["Data Engineer", "Senior Data Engineer", "Analytics Engineer"],
    "security": ["Security Engineer", "Senior Security Engineer"],
}

FIRST_NAMES = [
    "aisha",
    "arjun",
    "bea",
    "carlos",
    "chloe",
    "dev",
    "emeka",
    "fatima",
    "gabriel",
    "hiro",
    "ines",
    "jonas",
    "kavya",
    "liam",
    "lucia",
    "mei",
    "nadia",
    "omar",
    "priya",
    "rafael",
    "sara",
    "tomas",
    "yuki",
    "zane",
    "noah",
    "leila",
    "ivan",
    "amara",
    "felix",
    "rosa",
]
LAST_NAMES = [
    "ahmed",
    "bauer",
    "costa",
    "dubois",
    "eriksen",
    "fernandes",
    "garcia",
    "haddad",
    "iyer",
    "jensen",
    "kim",
    "lopez",
    "mensah",
    "nakamura",
    "okoro",
    "park",
    "quinn",
    "rossi",
    "silva",
    "tanaka",
    "usman",
    "varga",
    "walsh",
    "xu",
    "yilmaz",
    "zhou",
    "novak",
    "reyes",
    "shah",
    "berg",
]
LOCATIONS = ["Bengaluru", "Berlin", "London", "Toronto", "Austin", "Remote"]

# (id, name, owner team, criticality, description)
SERVICES = [
    (
        "payment-service",
        "Payment Service",
        "payments",
        "critical",
        "Takes card and wallet payments at checkout, calls the card processor and records every "
        "payment attempt in its Postgres database.",
    ),
    (
        "billing-service",
        "Billing Service",
        "payments",
        "high",
        "Creates invoices and subscription charges, and retries failed charges through "
        "payment-service.",
    ),
    (
        "fraud-detection",
        "Fraud Detection",
        "payments",
        "high",
        "Scores every payment for fraud risk in real time, using features that data-pipeline "
        "computes.",
    ),
    (
        "auth-service",
        "Auth Service",
        "platform",
        "critical",
        "Issues and verifies session tokens for every NovaTech product, with a token cache in "
        "front of user-service.",
    ),
    (
        "api-gateway",
        "API Gateway",
        "platform",
        "critical",
        "The single public entry point: routing, rate limits and token checks before requests "
        "reach internal services.",
    ),
    (
        "user-service",
        "User Service",
        "platform",
        "high",
        "Stores user accounts, profiles and preferences.",
    ),
    (
        "notification-service",
        "Notification Service",
        "platform",
        "medium",
        "Sends email, SMS and push notifications for orders, payments and account changes.",
    ),
    (
        "search-api",
        "Search API",
        "data",
        "medium",
        "Product search for the storefront, served from indexes that data-pipeline maintains.",
    ),
    (
        "data-pipeline",
        "Data Pipeline",
        "data",
        "medium",
        "Batch and streaming jobs that load orders, products and events into the warehouse and "
        "the search indexes, and run their schema migrations.",
    ),
    (
        "secrets-vault",
        "Secrets Vault",
        "security",
        "critical",
        "Stores and rotates API keys, database credentials and signing keys for every service.",
    ),
]

DEPENDS_ON = {
    "payment-service": ["auth-service", "user-service", "fraud-detection"],
    "billing-service": ["payment-service"],
    "fraud-detection": ["data-pipeline"],
    "auth-service": ["user-service"],
    "api-gateway": ["auth-service", "payment-service", "search-api"],
    "user-service": [],
    "notification-service": ["user-service"],
    "search-api": ["data-pipeline"],
    "data-pipeline": [],
    "secrets-vault": [],
}

# The security team's services are visible to the security team only.
TEAM_ONLY_SERVICES = ["secrets-vault"]


def build_org(world: World) -> None:
    for team_id, name, manager_id in TEAMS:
        # manager_id is filled in at load time: teams and employees reference each other.
        world.teams.append(Team(id=team_id, name=name, department="Engineering"))
        world.team_managers[team_id] = manager_id

    for employee_id, name, title, team_id, role, location in NAMED_EMPLOYEES:
        world.employees.append(_employee(employee_id, name, title, team_id, role, location))

    pairs = [(first, last) for first in FIRST_NAMES for last in LAST_NAMES]
    chosen = iter(world.rng.sample(pairs, sum(GENERATED_ENGINEERS.values())))
    for team_id, count in GENERATED_ENGINEERS.items():
        for _ in range(count):
            first, last = next(chosen)
            world.employees.append(
                _employee(
                    f"{first}-{last}",
                    f"{first.capitalize()} {last.capitalize()}",
                    world.choice(TITLES[team_id]),
                    team_id,
                    Role.ENGINEER,
                    world.choice(LOCATIONS),
                )
            )

    for service_id, name, owner, criticality, description in SERVICES:
        world.services.append(
            Service(
                id=service_id,
                name=name,
                description=description,
                criticality=criticality,
                environment="production",
                repository=f"https://git.novatech.example/{owner}/{service_id}",
                owner_team_id=owner,
                visibility=(
                    Visibility.TEAM if service_id in TEAM_ONLY_SERVICES else Visibility.PUBLIC
                ),
            )
        )

    for service_id, upstreams in DEPENDS_ON.items():
        for upstream in upstreams:
            world.dependencies.append(
                ServiceDependency(service_id=service_id, depends_on_id=upstream)
            )


def _employee(
    employee_id: str, name: str, title: str, team_id: str, role: Role, location: str
) -> Employee:
    return Employee(
        id=employee_id,
        name=name,
        email=f"{employee_id}@novatech.example",
        title=title,
        team_id=team_id,
        role=role,
        location=location,
        status="active",
    )
