# Row-level security for hundreds of users, managed from one table

![CI](https://github.com/HMUI-Tech/warehouse-rls-at-scale/actions/workflows/ci.yml/badge.svg)

**Problem:** 500 people need access to the same sales table, but each may see only their company, their region, or a combination. Managing that per user does not scale, and getting it wrong is a data leak.

**Approach:** access is granted to **groups**, not users. Group membership is synced from Entra ID into one table, and a T-SQL **security policy** filters every query on `sales.orders` automatically, in every tool (Power BI, SQL clients, notebooks, AI agents).

**Proof:** CI starts a real SQL Server 2022, impersonates **every one of the 500 users**, and checks that each sees exactly the rows (count and sum) that an independent Python implementation says they should.

## How it works

```mermaid
flowchart LR
    E[Entra ID groups] -->|scheduled sync<br/>one transaction| M[(security.group_member)]
    S[(security.group_scope<br/>group → company / region<br/>NULL = all)] --> F
    M --> F[security.fn_order_access<br/>inline TVF, USER_NAME]
    F --> P[SECURITY POLICY<br/>FILTER PREDICATE]
    P --> O[(sales.orders)]
    U[any query by any user] --> O
```

| Piece | File | Notes |
|---|---|---|
| Tables | `sql/01_tables.sql` | `group_scope` uses `NULL` for "all", so one row covers "all regions of C101" |
| Policy | `sql/02_row_level_security.sql` | Inline, schema-bound function. **Deny by default**: no group means no rows |
| Permissions | `sql/03_permissions.sql` | One `report_reader` role; `DENY` on the `security` schema so nobody can see who has access to what |
| Sync | `rls/sync_groups.py` | Full refresh from a Graph-style export in one transaction, so a report never sees a half-synced table |

Adding a person means adding them to an Entra group. Adding a new kind of access means one row in `group_scope`. No SQL changes, no per-user setup.

## What the tests prove

| Test | Guarantees |
|---|---|
| `test_every_user_sees_exactly_their_rows` | All 500 users: row count **and** amount match the reference implementation |
| `test_deny_by_default` | The ~100 users without any group see nothing |
| `test_admin_group_sees_everything` | ETL service account and finance see all rows |
| `test_two_groups_give_the_union_not_the_intersection` | Several group memberships combine with OR, not AND |
| `test_group_with_two_scopes` | One group can cover several company/region pairs |
| `test_report_users_cannot_read_security_tables` | The access mapping itself is hidden |
| `test_filters_cannot_be_bypassed_with_a_where_clause` | `WHERE 1 = 1 OR …` cannot widen access |
| `test_removing_a_member_takes_effect_after_sync` | Access is revoked after the next sync, then restored |

## Run it

Needs Docker.

```bash
docker run -d --name mssql -e ACCEPT_EULA=Y -e MSSQL_SA_PASSWORD='Local_Dev_Only_1!' -p 1433:1433 \
  mcr.microsoft.com/mssql/server:2022-latest
pip install -r requirements.txt
MSSQL_SA_PASSWORD='Local_Dev_Only_1!' python -m pytest -v -s
```

## Choosing where to enforce access

The trade-offs between warehouse RLS, semantic-model RLS and filtering in the application, and what changes on **Microsoft Fabric Warehouse**, are in **[docs/design.md](docs/design.md)**.
