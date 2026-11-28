"""Deterministic synthetic data: orders, access groups and an Entra-style group membership export."""
import datetime as dt
import random

COMPANIES = ["C100", "C101", "C102", "C103", "C104"]
REGIONS = ["NORTH", "SOUTH", "EAST", "WEST"]
N_USERS = 500
DOMAIN = "contoso.example"

# group -> (company_code, region); None = all
GROUP_SCOPES = {
    "finance_all": [(None, None)],
    "platform_etl": [(None, None)],
    **{f"company_{c}": [(c, None)] for c in COMPANIES},
    **{f"region_{r}": [(None, r)] for r in REGIONS},
    "c101_north_site_managers": [("C101", "NORTH")],
    "southern_subsidiaries": [("C103", "SOUTH"), ("C104", "SOUTH")],   # one group, two scopes
}


def users():
    return [f"user{i:03d}@{DOMAIN}" for i in range(1, N_USERS + 1)]


def orders(seed=7, n=10000):
    rng = random.Random(seed)
    start = dt.date(2025, 1, 1)
    return [(i, rng.choice(COMPANIES), rng.choice(REGIONS),
             start + dt.timedelta(days=rng.randrange(365)), round(rng.uniform(100, 25000), 2))
            for i in range(1, n + 1)]


def membership(seed=11):
    """What a Microsoft Graph export of group members would give us: {group: [upn, ...]}."""
    rng = random.Random(seed)
    groups = {g: [] for g in GROUP_SCOPES}
    assignable = [g for g in GROUP_SCOPES if g not in ("finance_all", "platform_etl")]
    for i, u in enumerate(users()):
        if i < 5:
            groups["finance_all"].append(u)
            continue
        for g in rng.sample(assignable, rng.choice([0, 1, 1, 1, 2])):   # ~20% have no access at all
            groups[g].append(u)
    groups["platform_etl"].append(f"etl-service@{DOMAIN}")
    return groups


def expected_visible(order_rows, groups):
    """Reference implementation in Python: which orders each user should see."""
    scopes_by_user = {}
    for g, members in groups.items():
        for u in members:
            scopes_by_user.setdefault(u, []).extend(GROUP_SCOPES[g])
    result = {}
    for u in set(users()) | set(scopes_by_user):
        scopes = scopes_by_user.get(u, [])
        rows = [o for o in order_rows
                if any((c is None or c == o[1]) and (r is None or r == o[2]) for c, r in scopes)]
        result[u] = (len(rows), round(sum(o[4] for o in rows), 2))
    return result
