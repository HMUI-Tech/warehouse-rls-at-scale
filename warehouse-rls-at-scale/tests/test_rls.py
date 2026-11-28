"""Run against a real SQL Server (see .github/workflows/ci.yml). Every test impersonates real users."""
import copy
import time

import pymssql
import pytest

from rls import data
from rls.setup_db import setup
from rls.sync_groups import sync

ORDERS = data.orders()
GROUPS = data.membership()


@pytest.fixture(scope="module")
def con():
    c = setup()
    yield c
    c.close()


def as_user(con, user, sql):
    cur = con.cursor()
    cur.execute(f"EXECUTE AS USER = '{user}'")
    try:
        cur.execute(sql)
        return cur.fetchall()
    finally:
        cur.execute("REVERT")


def visible(con, user):
    count, total = as_user(con, user, "SELECT COUNT(*), COALESCE(SUM(amount_eur), 0) FROM sales.orders")[0]
    return count, round(float(total), 2)


def test_every_user_sees_exactly_their_rows(con):
    """The main check: all 500 users, compared with an independent Python implementation."""
    expected = data.expected_visible(ORDERS, GROUPS)
    started = time.time()
    wrong = {u: (visible(con, u), exp) for u, exp in expected.items() if visible(con, u) != exp}
    print(f"\nchecked {len(expected)} users in {time.time() - started:.1f}s")
    assert not wrong, f"{len(wrong)} users see the wrong rows, e.g. {list(wrong.items())[:3]}"


def test_deny_by_default(con):
    no_access = [u for u in data.users() if not any(u in m for m in GROUPS.values())]
    assert no_access, "test data should contain users without any group"
    assert all(visible(con, u) == (0, 0.0) for u in no_access)


def test_admin_group_sees_everything(con):
    assert visible(con, f"etl-service@{data.DOMAIN}")[0] == len(ORDERS)
    assert visible(con, data.users()[0])[0] == len(ORDERS)       # finance_all


def groups_of(user):
    return {g for g, members in GROUPS.items() if user in members}


def test_two_groups_give_the_union_not_the_intersection(con):
    user = next(u for u in data.users() if groups_of(u) == {"company_C100", "region_NORTH"}) \
        if any(groups_of(u) == {"company_C100", "region_NORTH"} for u in data.users()) else None
    if user is None:
        pytest.skip("no user with exactly these two groups in this seed")
    union = sum(1 for o in ORDERS if o[1] == "C100" or o[2] == "NORTH")
    intersection = sum(1 for o in ORDERS if o[1] == "C100" and o[2] == "NORTH")
    assert visible(con, user)[0] == union > intersection


def test_group_with_two_scopes(con):
    member = next(u for u in GROUPS["southern_subsidiaries"] if groups_of(u) == {"southern_subsidiaries"})
    rows = as_user(con, member, "SELECT DISTINCT company_code, region FROM sales.orders")
    assert set(rows) == {("C103", "SOUTH"), ("C104", "SOUTH")}


def test_report_users_cannot_read_security_tables(con):
    with pytest.raises(pymssql.Error):
        as_user(con, data.users()[10], "SELECT TOP 1 * FROM security.group_member")


def test_filters_cannot_be_bypassed_with_a_where_clause(con):
    user = next(u for u in data.users() if groups_of(u) == {"company_C102"})
    assert as_user(con, user, "SELECT COUNT(*) FROM sales.orders WHERE company_code = 'C100'")[0][0] == 0
    assert as_user(con, user, "SELECT COUNT(*) FROM sales.orders WHERE 1 = 1 OR company_code <> 'C102'")[0][0] \
        == sum(1 for o in ORDERS if o[1] == "C102")


def test_removing_a_member_takes_effect_after_sync(con):
    user = GROUPS["c101_north_site_managers"][0]
    before = visible(con, user)[0]
    changed = copy.deepcopy(GROUPS)
    for members in changed.values():
        if user in members:
            members.remove(user)
    try:
        added, removed = sync(con, changed)
        assert added == 0 and removed >= 1
        assert before > 0 and visible(con, user) == (0, 0.0)
    finally:
        sync(con, GROUPS)
    assert visible(con, user)[0] == before
