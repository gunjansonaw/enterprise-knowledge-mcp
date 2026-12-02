"""Deployments: the five story deployments from Appendix B, plus background ones.

IDs follow time order, so the story IDs pin the background deployments into four windows.
Versions form a believable chain per service: payment-service runs v2.8.0 before dep-0031
ships v2.8.1, the rollback in dep-0032 returns it to v2.8.0, and the next production release
is v2.8.2, which restores the pool size (ENG-18342).
"""

from dataclasses import dataclass
from datetime import datetime, timedelta

from clearance.knowledge.models import Deployment, Visibility
from clearance.knowledge.seed.org import TEAM_ONLY_SERVICES
from clearance.knowledge.seed.world import World, utc

TOTAL = 50

Version = tuple[int, int, int]


@dataclass(frozen=True)
class StoryDeploy:
    number: int
    service: str
    version: Version
    deployer: str  # employee ID, or "<team>:<n>" for the n-th generated engineer of a team
    at: datetime
    status: str = "succeeded"


STORY = [
    StoryDeploy(12, "data-pipeline", (1, 9, 0), "data:0", utc("2026-10-29 10:15")),
    StoryDeploy(24, "auth-service", (3, 4, 1), "platform-engineer", utc("2026-11-08 14:02")),
    StoryDeploy(25, "auth-service", (3, 4, 2), "platform-engineer", utc("2026-11-08 14:24")),
    StoryDeploy(
        31,
        "payment-service",
        (2, 8, 1),
        "payments-engineer",
        utc("2026-11-14 08:55"),
        status="rolled_back",
    ),
    StoryDeploy(32, "payment-service", (2, 8, 0), "payments-engineer", utc("2026-11-14 09:41")),
]

# (first number, last number, start, end): background deployments between the story ones.
WINDOWS = [
    (1, 11, utc("2026-10-01 00:00"), utc("2026-10-29 10:00")),
    (13, 23, utc("2026-10-29 10:30"), utc("2026-11-08 13:45")),
    (26, 30, utc("2026-11-08 15:00"), utc("2026-11-14 08:30")),
    (33, 50, utc("2026-11-14 10:30"), utc("2026-11-15 11:30")),
]

# No payment-service deploy close to INC-1042, so "which deployment caused it" has one answer.
PAYMENT_QUIET = (utc("2026-11-13 00:00"), utc("2026-11-14 12:00"))
# The first slot after this time ships the real fix, payment-service v2.8.2.
FIX_AFTER = utc("2026-11-15 07:00")

# Last production version before each service's first story deployment.
ANCHORS: dict[str, Version] = {
    "payment-service": (2, 8, 0),
    "auth-service": (3, 4, 0),
    "data-pipeline": (1, 8, 3),
}
# First production version of every other service in the window.
STARTS: dict[str, Version] = {
    "billing-service": (1, 14, 0),
    "fraud-detection": (0, 9, 2),
    "api-gateway": (5, 2, 1),
    "user-service": (2, 3, 0),
    "notification-service": (1, 6, 4),
    "search-api": (3, 1, 0),
    "secrets-vault": (1, 2, 0),
}

STAGING_SHARE = 0.35


def deployment_id(number: int) -> str:
    return f"dep-{number:04d}"


def build_deployments(world: World) -> None:
    service_ids = [s.id for s in world.services]
    slots: dict[int, dict] = {}

    for first, last, start, end in WINDOWS:
        times = sorted(world.moment(start, end) for _ in range(first, last + 1))
        for number, at in zip(range(first, last + 1), times, strict=True):
            service = world.choice(service_ids)
            while service == "payment-service" and PAYMENT_QUIET[0] <= at < PAYMENT_QUIET[1]:
                service = world.choice(service_ids)
            staging = world.rng.random() < STAGING_SHARE
            slots[number] = {
                "service": service,
                "at": at,
                "staging": staging,
                "status": "succeeded",
            }

    fix = next((n for n in sorted(slots) if n > 32 and slots[n]["at"] >= FIX_AFTER), TOTAL)
    slots[fix].update(service="payment-service", staging=False)
    slots[fix]["deployer"] = "payments-engineer"

    for story in STORY:
        slots[story.number] = {
            "service": story.service,
            "at": story.at,
            "staging": False,
            "status": story.status,
            "deployer": _deployer(world, story.deployer),
            "version": story.version,
        }

    versions = _versions(slots)
    for number in sorted(slots):
        slot = slots[number]
        service = world.service(slot["service"])
        deployer = slot.get("deployer") or world.choice(world.engineers(service.owner_team_id)).id
        world.deployments.append(
            Deployment(
                id=deployment_id(number),
                service_id=service.id,
                version=versions[number],
                environment="staging" if slot["staging"] else "production",
                deployed_by_id=deployer,
                status=slot["status"],
                deployed_at=slot["at"],
                owner_team_id=service.owner_team_id,
                visibility=(
                    Visibility.TEAM if service.id in TEAM_ONLY_SERVICES else Visibility.PUBLIC
                ),
            )
        )


def _deployer(world: World, ref: str) -> str:
    if ":" in ref:
        team_id, index = ref.split(":")
        return world.engineers(team_id)[int(index)].id
    return ref


def _versions(slots: dict[int, dict]) -> dict[int, str]:
    """Give every slot a version: a production chain per service, staging as release candidates."""
    out: dict[int, str] = {}
    for service in sorted({s["service"] for s in slots.values()}):
        numbers = [n for n in sorted(slots) if slots[n]["service"] == service]
        production = [n for n in numbers if not slots[n]["staging"]]
        chain = _production_chain(service, production, slots)
        out.update({n: _fmt(v) for n, v in chain.items()})

        # A staging deploy carries the next production version as a release candidate.
        rc = 0
        for n in numbers:
            if not slots[n]["staging"]:
                rc = 0
                continue
            rc += 1
            later = [chain[p] for p in production if p > n]
            earlier = [chain[p] for p in production if p < n]
            if later:
                target = later[0]
            elif earlier:
                target = _bump(max(earlier))
            else:
                target = STARTS[service]
            out[n] = f"{_fmt(target)}-rc.{rc}"
    return out


def _production_chain(
    service: str, production: list[int], slots: dict[int, dict]
) -> dict[int, Version]:
    fixed = [n for n in production if "version" in slots[n]]
    if not fixed:
        version = STARTS[service]
        chain = {}
        for n in production:
            chain[n] = version
            version = _bump(version)
        return chain

    before = [n for n in production if n < fixed[0]]
    after = [n for n in production if n > fixed[-1]]
    chain = dict(zip(before, _ending_at(ANCHORS[service], len(before)), strict=True))
    chain.update({n: slots[n]["version"] for n in fixed})
    version = _bump(max(slots[n]["version"] for n in fixed))
    for n in after:
        chain[n] = version
        version = _bump(version)
    return chain


def _ending_at(anchor: Version, count: int) -> list[Version]:
    """`count` versions in ascending order, the last one being `anchor`."""
    out = [anchor]
    major, minor, patch = anchor
    while len(out) < count:
        if patch > 0:
            patch -= 1
        else:
            minor, patch = minor - 1, 4
        out.append((major, minor, patch))
    return list(reversed(out[:count]))


def _bump(version: Version) -> Version:
    return (version[0], version[1], version[2] + 1)


def _fmt(version: Version) -> str:
    return "v{}.{}.{}".format(*version)


def production_deploys_before(world: World, service_id: str, moment: datetime) -> list[Deployment]:
    """Production deployments of a service shortly before `moment`, newest first."""
    return sorted(
        (
            d
            for d in world.deployments
            if d.service_id == service_id
            and d.environment == "production"
            and moment - timedelta(hours=2) <= d.deployed_at < moment
        ),
        key=lambda d: d.deployed_at,
        reverse=True,
    )
