# ClaimMesh private dashboard

The public site redirects `/admin` to the existing Render backend. The backend only enables this page and its data routes when both admin environment variables are set. Dashboard access uses a separate password and a server-side session. Sessions expire after two hours and on a backend restart. Signing out revokes the current session.

## Set up the database

1. In ClaimMesh’s Supabase project, open **Authentication → Audit Logs** and enable **Write audit logs to the database**. This starts recording sign-ins in `auth.audit_log_entries`. The dashboard can report events available in that table. Saving the setting does not import older events from the Logs viewer. The dashboard displays its earliest recorded sign-in date. [Supabase Auth audit logs](https://supabase.com/docs/guides/auth/audit-logs)
2. Run [the database setup SQL](sql/install_admin_dashboard.sql) as the project’s database owner in the Supabase SQL Editor. Do not add `claimmesh_admin` to the Data API’s exposed schemas.
3. Connect as the database owner with `psql`, then run `ALTER ROLE claimmesh_dashboard LOGIN;` and `\password claimmesh_dashboard`. Enter a separate generated database password into the prompt. The role can read the dashboard’s limited views, and it can insert fact-check usage rows. It cannot access raw Auth tables through these grants.
4. In Supabase **Connect**, copy the **Session pooler** connection string. Use the `claimmesh_dashboard.<project-ref>` username and the password from step 3. Use `sslmode=verify-full`. For Supabase’s shared pooler, `sslrootcert=system` in the Render setting selects the bundled Supabase CA. To use a different certificate, set `sslrootcert` to the downloaded CA file’s absolute path. [Supabase TLS setup](https://supabase.com/docs/guides/platform/ssl-enforcement)

## Choose the dashboard password

In a local terminal, from the repository’s `backend` folder, run:

```text
python -m app.admin_credentials
```

Enter and confirm the password at the hidden prompts. Use a unique password with at least 16 characters. The command prints the verifier to copy into Render. Keep it private, and enter only your password in the dashboard’s sign-in form.

## Configure the existing Render service

In **Render → claimmesh-backend-rumu → Environment**, set these production-only values:

| Variable | Value |
| --- | --- |
| `CLAIMMESH_ADMIN_PASSWORD_HASH` | The `scrypt$…` verifier from the local password prompt |
| `CLAIMMESH_ADMIN_DATABASE_URL` | The verified TLS connection string for `claimmesh_dashboard` |

Deploy the updated backend and website, then visit `/admin`. Test that the dashboard refuses a wrong password, accepts your chosen password, and locks after sign-out. Sign into the extension once and run a check to verify that both events appear. Rotating the dashboard password requires generating a new verifier and restarting the service with it.

## What the counts mean

- **Successful sign-ins** count Supabase `login` events. Session refreshes and visits using an existing session are excluded. Provider is shown only when Supabase supplies it.
- **Fact-check requests** include web and extension activity, including cached results returned for submitted requests. Extension events use the verified account ID. Website guest checks have no email association.
- The database stores timestamps and counts, plus check surface, input type, and outcome. It does not store post text or links for dashboard analytics. Check metrics begin after setup. A process restart or unavailable metrics database can cause an in-flight activity record to be missed without failing the public checker.
