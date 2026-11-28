# Design notes

## Where to enforce row-level access

| Option | Strength | Weakness | Use when |
|---|---|---|---|
| **Warehouse RLS** (this repo) | Applies to *every* client: SQL, notebooks, Power BI DirectQuery/Direct Lake, AI agents querying SQL | Only on the SQL side; does not protect Import-mode copies of the data | Many tools or agents read the same tables |
| **Semantic model RLS** (Power BI roles, DAX) | Native in Power BI, works with Import mode, testable with "View as" | Only protects that model; SQL users and agents that bypass it see everything | Power BI is the only consumer |
| **Filtering in the application / API** | Full control, any logic | Every app re-implements it; one missed filter is a leak | Data is only reachable through that app |

A common setup uses warehouse RLS as the base layer, with semantic-model RLS on top for Import-mode models. Both read from the same `group_scope` table, so the rules are defined once.

## Design decisions

- **Groups, not users.** Access follows HR/Entra changes without any database change. Users are never written into SQL by hand.
- **NULL = all.** One row per rule instead of one row per company × region. Fewer rows means fewer chances to get it wrong.
- **Deny by default.** Missing configuration leads to "sees nothing", never "sees everything".
- **Inline, schema-bound predicate.** Multi-statement functions or scalar UDFs in predicates are much slower, because they run per row.
- **Mapping hidden from report users.** Who can see what is itself sensitive.
- **Transactional full-refresh sync.** Simple to reason about, and readers never see a partly updated mapping. At tens of thousands of memberships a delta sync would be better.

## Microsoft Fabric Warehouse

The policy uses standard T-SQL RLS (inline TVF + `CREATE SECURITY POLICY … ADD FILTER PREDICATE`), and `USER_NAME()` returns the Entra UPN, which is why the tests use UPN-style user names. Differences to plan for:

- People get access through workspace/item permissions and `GRANT`, not `CREATE USER … WITHOUT LOGIN` (that is only how the tests impersonate users on SQL Server).
- Fabric Warehouse has no user-defined indexes. Keep `group_member` small and filtered by `user_principal`. Its size is members × groups, not data volume.
- Check RLS behaviour in the SQL analytics endpoint and Direct Lake mode separately before relying on it.

## Known limits

- **Side channels.** Like all predicate-based RLS, a determined user can infer hidden values through carefully crafted queries (for example divide-by-zero errors). RLS limits access; it does not replace keeping very sensitive data in a separate table or database.
- **Sync delay.** Revocation takes effect at the next sync, so schedule it according to how fast access must be removed.
