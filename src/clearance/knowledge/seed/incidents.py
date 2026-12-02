"""Incidents: the four stories from Appendix B, plus 16 background incidents.

Background incidents stay away from payment-service and its dependencies in November, and
from secrets-vault, so questions about the story incidents have one clear answer.
"""

from dataclasses import dataclass
from datetime import timedelta

from clearance.knowledge.models import Deployment, Incident, RecordType, Visibility
from clearance.knowledge.seed.deployments import STORY as STORY_DEPLOYS
from clearance.knowledge.seed.deployments import deployment_id
from clearance.knowledge.seed.world import SEED_NOW, World, iso, team, utc

TOTAL = 20
STORY_KEYS = ["INC-1003", "INC-1042", "INC-1060", "INC-1077"]

# Payment-service and everything it depends on: no background incidents for them from here on.
NOVEMBER = utc("2026-11-01 00:00")
PAYMENT_CHAIN = ["payment-service", "auth-service", "user-service", "fraud-detection"]
# No background incident around the flagship day, so "what failed yesterday" has one answer.
FLAGSHIP_DAY = (utc("2026-11-13 10:00"), utc("2026-11-14 20:00"))


def build_incidents(world: World) -> None:
    _story_incidents(world)
    _background_incidents(world)
    world.incidents.sort(key=lambda i: i.started_at)


# --- Story incidents -----------------------------------------------------------------------


def _story_incidents(world: World) -> None:
    data_engineer = world.engineers("data")[0]
    world.incidents += [
        Incident(
            id="INC-1042",
            key="INC-1042",
            title="payment-service checkout failures after v2.8.1",
            severity="SEV1",
            status="resolved",
            service_id="payment-service",
            root_cause=(
                "Deployment dep-0031 shipped payment-service v2.8.1 at 08:55 UTC. It lowered the "
                "database connection pool (db.pool.max_size) from 50 to 10. At normal checkout "
                "volume the pool ran out, requests waited for a connection and timed out, and "
                "about 30% of checkouts failed. Rolling back to v2.8.0 in dep-0032 restored the "
                "pool size; errors stopped at 09:59, 47 minutes after they started. Follow-up: "
                "ENG-18342."
            ),
            timeline=_timeline(
                ("2026-11-14 08:55", "dep-0031 ships payment-service v2.8.1 to production"),
                ("2026-11-14 09:12", "Connection pool timeout alerts; about 30% of checkouts fail"),
                ("2026-11-14 09:20", "INC-1042 opened as SEV1, owned by the Payments team"),
                ("2026-11-14 09:41", "Rollback to v2.8.0 in dep-0032"),
                ("2026-11-14 09:59", "Error rate back to baseline; incident resolved"),
            ),
            caused_by_deployment_id="dep-0031",
            started_at=utc("2026-11-14 09:12"),
            resolved_at=utc("2026-11-14 09:59"),
            owner_team_id="payments",
            visibility=Visibility.TEAM,
        ),
        Incident(
            id="INC-1077",
            key="INC-1077",
            title="auth-service login failures after v3.4.1",
            severity="SEV2",
            status="resolved",
            service_id="auth-service",
            root_cause=(
                "Deployment dep-0024 shipped auth-service v3.4.1, which set the token cache TTL "
                "to 0 by mistake. Every token looked expired, so logins failed for 23 minutes. "
                "Hotfix v3.4.2 in dep-0025 restored the 300-second TTL. Follow-up: ENG-18290."
            ),
            timeline=_timeline(
                ("2026-11-08 14:02", "dep-0024 ships auth-service v3.4.1 to production"),
                ("2026-11-08 14:05", "Login error rate jumps to about 40%"),
                ("2026-11-08 14:10", "INC-1077 opened as SEV2, owned by the Platform team"),
                ("2026-11-08 14:24", "Hotfix v3.4.2 ships in dep-0025"),
                ("2026-11-08 14:28", "Logins healthy again; incident resolved"),
            ),
            caused_by_deployment_id="dep-0024",
            started_at=utc("2026-11-08 14:05"),
            resolved_at=utc("2026-11-08 14:28"),
            owner_team_id="platform",
            visibility=Visibility.TEAM,
        ),
        Incident(
            id="INC-1003",
            key="INC-1003",
            title="search-api latency up tenfold after data-pipeline v1.9.0",
            severity="SEV3",
            status="resolved",
            service_id="search-api",
            root_cause=(
                "Deployment dep-0012 shipped data-pipeline v1.9.0, whose schema migration dropped "
                "the products_title_idx index that search-api relies on. Product searches fell "
                "back to sequential scans and search-api p95 latency rose from about 200 ms to "
                "about 2 s. Re-adding the index fixed it the same day. Follow-up: ENG-18120."
            ),
            timeline=_timeline(
                ("2026-10-29 10:15", "dep-0012 ships data-pipeline v1.9.0 with a migration"),
                ("2026-10-29 10:30", "search-api p95 latency climbs from about 200 ms to 2 s"),
                ("2026-10-29 10:41", "INC-1003 opened as SEV3, owned by the Data team"),
                ("2026-10-29 15:20", f"{data_engineer.name} re-adds products_title_idx"),
                ("2026-10-29 15:30", "search-api p95 back to about 190 ms; incident resolved"),
            ),
            caused_by_deployment_id="dep-0012",
            started_at=utc("2026-10-29 10:30"),
            resolved_at=utc("2026-10-29 15:30"),
            owner_team_id="data",
            visibility=Visibility.PUBLIC,
        ),
        Incident(
            id="INC-1060",
            key="INC-1060",
            title="secrets-vault API key exposed in a CI log",
            severity="SEV1",
            status="resolved",
            service_id="secrets-vault",
            root_cause=(
                "A debug flag in the shared build image printed environment variables, which put "
                "a secrets-vault API key into the CI log for build 4471. The key was revoked and "
                "rotated 1 hour 52 minutes after it was found. Audit logs show no use of the key "
                "outside CI."
            ),
            timeline=_timeline(
                ("2026-11-03 09:40", "API key spotted in the CI log for build 4471"),
                ("2026-11-03 09:52", "Log purged from CI storage; key revoked"),
                ("2026-11-03 10:30", "New key rolled out to the three services that use it"),
                ("2026-11-03 11:32", "Rotation confirmed; incident resolved"),
            ),
            caused_by_deployment_id=None,
            started_at=utc("2026-11-03 09:40"),
            resolved_at=utc("2026-11-03 11:32"),
            owner_team_id="security",
            visibility=Visibility.RESTRICTED,
        ),
    ]
    world.restrict(RecordType.INCIDENT, "INC-1060", (team("security"),))


def _timeline(*events: tuple[str, str]) -> list[dict[str, str]]:
    return [{"at": iso(utc(at)), "event": event} for at, event in events]


# --- Background incidents ------------------------------------------------------------------


@dataclass(frozen=True)
class Template:
    title: str
    cause: str
    fix: str


DEPLOY_CAUSED = [
    Template(
        "{service} elevated 5xx errors after {version}",
        "Deployment {dep} shipped {service} {version}, which lowered the HTTP client timeout for "
        "calls to {upstream} to 200 ms. Normal upstream latency is above that, so about {pct}% "
        "of requests failed until the release was rolled back.",
        "Rolled back to the previous version",
    ),
    Template(
        "{service} p95 latency regression after {version}",
        "Deployment {dep} shipped {service} {version}, which added a query on the {table} table "
        "without an index. p95 latency rose from about {low} ms to {high} ms until a hotfix "
        "added the index.",
        "Hotfix added the missing index",
    ),
    Template(
        "{service} pods crash-looping after {version}",
        "Deployment {dep} shipped {service} {version} with debug request logging turned on. Log "
        "volume filled the node disks and the pods restarted in a loop.",
        "Turned debug logging off and cleared the disks",
    ),
    Template(
        "{service} errors from a default-on feature flag",
        "A feature flag added in {service} {version} (deployment {dep}) defaulted to on and sent "
        "every request through an unfinished code path that failed for about {pct}% of requests.",
        "Turned the flag off",
    ),
]

OTHER_CAUSES = [
    Template(
        "{service} internal TLS certificate expired",
        "The certificate for {service}'s internal endpoint expired. The renewal job had been "
        "failing silently for two weeks, so callers rejected the connection.",
        "Renewed the certificate by hand and fixed the renewal job",
    ),
    Template(
        "{service} capacity drop during a node upgrade",
        "A node pool upgrade drained {service} pods faster than replacements started, and "
        "capacity stayed below demand for about {mins} minutes.",
        "Paused the upgrade and added a pod disruption budget",
    ),
    Template(
        "{service} database connection storm",
        "Every {service} pod restarted at once after a config reload and opened its full "
        "connection pool together, hitting the database server's connection limit.",
        "Staggered the restarts and capped connections per pod",
    ),
    Template(
        "{service} overloaded by bot traffic",
        "Scripted traffic from one IP range sent {service} about five times its normal request "
        "rate.",
        "Tightened rate limits for that range at api-gateway",
    ),
    Template(
        "{service} scheduled job ran twice",
        "A scheduled job in {service} ran twice after a scheduler failover and doubled the load "
        "on its database for about {mins} minutes.",
        "Made the job take a lock before it runs",
    ),
]

RESTRICTED_INCIDENT = Template(
    "Credential-stuffing attempt against the api-gateway admin login",
    "About 4,000 login attempts with leaked credentials hit the api-gateway admin login from one "
    "network in an hour. None succeeded. The network is blocked and admin logins now lock after "
    "five failures.",
    "Blocked the network and added an admin login lockout",
)

TABLES = ["orders", "invoices", "sessions", "events", "products", "payments"]
SEVERITY_MINUTES = {"SEV2": (20, 90), "SEV3": (30, 240), "SEV4": (60, 480)}
FOLLOW_UP_ACTIONS = {
    "Rolled back to the previous version": "add a contract test for upstream timeouts",
    "Hotfix added the missing index": "add a CI check for queries without an index",
    "Turned debug logging off and cleared the disks": "alert on disk usage above 80%",
    "Turned the flag off": "default new feature flags to off",
    "Renewed the certificate by hand and fixed the renewal job": "alert when renewal fails",
    "Paused the upgrade and added a pod disruption budget": "add disruption budgets everywhere",
    "Staggered the restarts and capped connections per pod": "add a connection pooler",
    "Tightened rate limits for that range at api-gateway": "add per-network rate limits",
    "Made the job take a lock before it runs": "audit the other scheduled jobs for locks",
}


def _background_incidents(world: World) -> None:
    rng = world.rng
    numbers = [n for n in range(1000, 1100) if f"INC-{n}" not in STORY_KEYS]
    keys = sorted(rng.sample(numbers, TOTAL - len(STORY_KEYS)))

    story_deploys = {deployment_id(s.number) for s in STORY_DEPLOYS}
    candidates = [
        d
        for d in world.deployments
        if d.environment == "production"
        and d.id not in story_deploys
        and d.visibility is Visibility.PUBLIC
        and d.service_id != "payment-service"
        and d.deployed_at < SEED_NOW - timedelta(hours=12)
        and not FLAGSHIP_DAY[0] <= d.deployed_at < FLAGSHIP_DAY[1]
        and not (d.service_id in PAYMENT_CHAIN and d.deployed_at >= NOVEMBER - timedelta(hours=8))
    ]
    deploys = sorted(rng.sample(candidates, min(8, len(candidates))), key=lambda d: d.deployed_at)

    plan: list[tuple[Template, Deployment | None, Visibility]] = []
    visibilities = [Visibility.PUBLIC] * 11 + [Visibility.TEAM] * 4
    rng.shuffle(visibilities)
    for i, visibility in enumerate(visibilities):
        if i < len(deploys):
            plan.append((world.choice(DEPLOY_CAUSED), deploys[i], visibility))
        else:
            plan.append((world.choice(OTHER_CAUSES), None, visibility))
    plan.append((RESTRICTED_INCIDENT, None, Visibility.RESTRICTED))

    drafts = [_draft(world, template, deploy, visibility) for template, deploy, visibility in plan]
    drafts.sort(key=lambda d: d.started_at)
    for key_number, incident in zip(keys, drafts, strict=True):
        incident.id = incident.key = f"INC-{key_number}"
        incident.timeline.insert(
            1 if incident.caused_by_deployment_id else 0,
            {
                "at": iso(incident.started_at + timedelta(minutes=4)),
                "event": f"{incident.key} opened as {incident.severity}",
            },
        )
        incident.timeline.sort(key=lambda e: e["at"])
        world.incidents.append(incident)
        if incident.visibility is Visibility.RESTRICTED:
            world.restrict(RecordType.INCIDENT, incident.id, (team("security"),))


def _draft(
    world: World, template: Template, deploy: Deployment | None, visibility: Visibility
) -> Incident:
    rng = world.rng
    if visibility is Visibility.RESTRICTED:
        service_id, severity, owner = "api-gateway", "SEV2", "security"
        started = world.moment(utc("2026-10-05 00:00"), NOVEMBER)
    else:
        severity = rng.choices(["SEV2", "SEV3", "SEV4"], weights=[3, 5, 2])[0]
        if deploy is not None:
            service_id = deploy.service_id
            started = deploy.deployed_at + timedelta(minutes=rng.randint(10, 50))
        else:
            started = world.moment(utc("2026-09-20 00:00"), SEED_NOW - timedelta(hours=14))
            while FLAGSHIP_DAY[0] <= started < FLAGSHIP_DAY[1]:
                started = world.moment(utc("2026-09-20 00:00"), SEED_NOW - timedelta(hours=14))
            allowed = [
                s.id
                for s in world.services
                if s.id != "secrets-vault"
                and not (s.id in PAYMENT_CHAIN and started >= NOVEMBER - timedelta(days=1))
            ]
            service_id = world.choice(allowed)
        owner = world.service(service_id).owner_team_id

    low, high = SEVERITY_MINUTES.get(severity, (20, 90))
    resolved = started + timedelta(minutes=rng.randint(low, high))
    upstreams = world.depends_on(service_id) or ["user-service"]
    values = {
        "service": service_id,
        "version": deploy.version if deploy else "",
        "dep": deploy.id if deploy else "",
        "upstream": world.choice(upstreams),
        "pct": rng.randint(5, 40),
        "table": world.choice(TABLES),
        "low": rng.choice([120, 150, 180, 220]),
        "high": rng.choice([900, 1400, 2500, 4000]),
        "mins": int((resolved - started).total_seconds() // 60),
    }
    title = template.title.format(**values)

    timeline = []
    if deploy is not None:
        timeline.append(
            {
                "at": iso(deploy.deployed_at),
                "event": f"{deploy.id} ships {service_id} {deploy.version}",
            }
        )
    timeline += [
        {"at": iso(started), "event": f"Alert: {title}"},
        {"at": iso(resolved - timedelta(minutes=5)), "event": template.fix},
        {"at": iso(resolved), "event": "Incident resolved"},
    ]
    return Incident(
        id="",
        key="",
        title=title,
        severity=severity,
        status="resolved",
        service_id=service_id,
        root_cause=f"{template.cause.format(**values)} Fix: {template.fix.lower()}.",
        timeline=timeline,
        caused_by_deployment_id=deploy.id if deploy else None,
        started_at=started,
        resolved_at=resolved,
        owner_team_id=owner,
        visibility=visibility,
    )


def follow_up_action(incident: Incident) -> str:
    """The follow-up a background incident's postmortem and ticket propose."""
    for fix, action in FOLLOW_UP_ACTIONS.items():
        if fix.lower() in (incident.root_cause or "").lower():
            return action
    return "add an alert that would have caught this earlier"
