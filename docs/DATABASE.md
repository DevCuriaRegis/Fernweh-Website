# Database contract and permissions

Review sql/one.sql.in or sql/cmangos.sql.in. The installer expands only validated schema identifiers, quotes them and creates a fresh password for the localhost portal login. The SQL targets MariaDB 10.11 with the default role and routine syntax. Use one dedicated developer instance. Realm ID 1, schema fernportal and the local role names below are fixed. No server source, game DDL, grant on a game service account or game configuration edit is required.

The local DBA needs permission to inspect mysql.user and game columns, create the portal schema, logins, tables, views and routines, set their definers and issue the exact grants in the chosen SQL. Never run the website as that DBA. check.sql checks names and columns. It cannot establish semantic compatibility of a fork, detect every custom trigger or validate credential formats.

| Principal at localhost | Intended access |
| --- | --- |
| fernweb | Password-protected runtime account. Portal views, forum operations and approved procedures. No direct game reads, SQL administration or game table DDL. |
| fernweb_views | Locked definer. Public projections and the registration workflow, including account INSERT, pending lock/IP updates and realmcharacters membership. |
| fernweb_gate | Locked definer. Eligible account checks, bans, roster and ONE private inventory and active quests. |
| fernweb_security | Locked definer. Security history, credential updates and ONE session key invalidation. |
| fernweb_review | Locked definer. Saved location, home, cooldown, corpse and battleground checks plus portal review history. |
| arm3_fernportal and portrait_fernportal | Locked Armory and portrait view definers. |
| fernindex and fernobserve | Optional, separate Unix socket users. The former reads the selected world schema. The latter reads the status view and selected columns for activity, guilds, skills and events. |

The generated install.sql contains the complete grant list. Only forum sections, board definitions and their initial configuration are seeded. Sessions and correspondence use private local state. Owner access is independent of game GM level. The web process is a trusted boundary for account-scoped routines. Do not expose its login to arbitrary SQL clients. The runtime must not receive the offline readers' configuration.

Use SHOW GRANTS FOR 'fernweb'@'localhost' and inspect every definer after installation. The verifier checks selected projections and direct game-table denial. The installer reserves FWBOT as a bot name prefix. Review this convention, player privacy and custom authentication policies before testing. A multi-realm installation needs a separate review of account membership and character ownership.
