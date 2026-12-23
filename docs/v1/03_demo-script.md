# Demo script

How to replay, by hand and in front of an audience, the five steps of the [walkthrough](02_walkthrough.md). For each step: the command, what to show, what you must see, and what to say.

Rehearse it once from the reset to the end before showing it to anyone. Every output quoted here was captured on Denodo Platform 9.4.7.

## At a glance

| Step | Command | Lasts | The point to make |
|---|---|---|---|
| Reset (before the audience arrives) | `python run_demo.py --teardown`, `--platform`, `--render`, then `governance/10`, `20`, `30` in the VQL Shell | 3 min | none |
| 1. A data model you can trust | `dbt build --profiles-dir .. --target demo-odbc`, in each of the three projects | 3 min | descriptions and tests travel with the views |
| 1. The test that fails | the same `dbt build`, in `dbt/dbt_sales` | 40 s | bad data stops at the door |
| 2. Two areas | nothing to run | | consumers only see the published area |
| 3. Roles | `80_user_roles.vql` in the VQL Shell, then three accounts | 3 min | a role opens the door, and only the door |
| 4. Global Security Policies | `82`, `84`, `86` in the VQL Shell, then the same accounts | 4 min | same query, different answers |
| 5. A fourth data product | `CREATE DATABASE chinook_finance` in the VQL Shell, then `dbt build` in `dbt/dbt_finance` | 3 min | protected without touching a rule |
| 5. A right given by hand | `GRANT` in the VQL Shell, `analyst_bob`'s query, then *User management* | 3 min | a right given to a person bypasses the rules: access always goes through a role |

About ten minutes of commands. Count twenty-five to thirty minutes with the explanations.

## Before you start

- The setup of the [README](../../README.md#setup) is done: both repositories ([denodo-data-mesh-demo](https://github.com/vharcq/denodo-data-mesh-demo) and [dbt-denodo-extras](https://github.com/vharcq/dbt-denodo-extras)) cloned side by side, `dbt/profiles.yml` filled in, the Python environment active (`dbt --version` answers).
- One terminal, opened in the folder of this repository, with a font large enough to be read from the back of the room.
- Design Studio open in a browser, logged in as an administrator, with the VQL Shell open (*Tools > VQL Shell*).
- A second browser window, in private mode, on the Design Studio login page: it is where you log in as the demo accounts (steps 3 and 4). Their password is `demo_users_password` in `dbt/profiles.yml`.
- The file `data/invoice_line.csv` open in a text editor (used in step 1).

**Running a VQL file in the VQL Shell.** Click *Load* and pick the file, then open the arrow next to *Execute* and choose *Execute all*. The output ends with `#Errors: 0`. Run the files from `build/governance/`, never from `governance/`: they are the same files with the placeholders filled in (the path of `data/`, the password of the demo users), written by `python run_demo.py --render`. Show `governance/` in the editor: it is what the security team writes and reviews.

## Reset

Do this before the audience arrives. It removes every object of the demo from the server, then recreates the empty databases and the sources (the integration team's part, `platform/`), and writes the governance files ready to run:

```bash
python run_demo.py --teardown
python run_demo.py --platform
python run_demo.py --render
```

**You must see** `Done, no failure.` after `--platform`, and seven `written build/governance/...` lines after `--render`. On a server that never ran the demo, the teardown prints `skip ... (not there)` on every line: that is expected.

Then, in the VQL Shell, as administrator, run these three files of `build/governance/`, in this order:

| File | What it creates |
|---|---|
| `10_security_staging.vql` | the identity mappings: which labels each buyer handles, which customers each sales rep follows |
| `20_tags.vql` | the tag vocabulary (`class_pii`, `class_cost`, ...), attached to nothing yet |
| `30_users.vql` | the seven demo users, with no role |

`30_users.vql` fails on a user that already exists: run it after the teardown, not twice.

At this point the server has sources, tags and users, and no view and no rule.

## Step 1. A data model you can trust

**Say.** "Each team's data product is a folder of text files. Every view is one query, and every view and column has its description written next to it. One command builds everything in Denodo, in the right order, and tests it."

**Show in the editor** the project of the Music team, `dbt/dbt_music`:

- `models/marts/iv_catalog.sql`: one view is one `SELECT`;
- `models/marts/_models.yml`: the description of the view and of each column, next to its tests (for instance `cost_price`: *"Purchase cost of one unit of the track, in euros. Confidential."*).

Then build it, from its folder. `--target demo-odbc` is dbt's connection to Denodo, in `dbt/profiles.yml`:

```bash
cd dbt/dbt_music
dbt build --profiles-dir .. --target demo-odbc
```

**You must see** `Done. PASS=21 WARN=0 ERROR=0 SKIP=0 NO-OP=0 REUSED=0 TOTAL=21`.

Then the two other products, in that order (Analytics reads what Music and Sales publish):

```bash
cd ../dbt_sales
dbt build --profiles-dir .. --target demo-odbc
cd ../dbt_analytics
dbt build --profiles-dir .. --target demo-odbc
```

About a minute each: use them to explain the three products (Music, Sales, Analytics) while the lines scroll. **You must see** `PASS=24` for Sales and `PASS=8` for Analytics, both with `ERROR=0`.

**Show in Design Studio.** Refresh the tree. Open the database `chinook_music`, then the view `iv_catalog`, and show its description and the description of its columns (for instance `cost_price`: *"Purchase cost of one unit of the track, in euros. Confidential."*).

**Say.** "Nobody typed these descriptions in Denodo. They come from the project, they were reviewed with it, and they are written again at every deployment."

### The test that fails

**Say.** "Now let us break the data. I add an invoice line for invoice 99, which does not exist."

In `data/invoice_line.csv`, add this line at the end and save:

```
5,99,1,1
```

```bash
cd ../dbt_sales
dbt build --profiles-dir .. --target demo-odbc
```

**You must see** two failed tests, three skipped steps and an error at the end:

```
FAIL 1 relationships_stg_invoice_line_invoice_id__invoice_id__ref_stg_invoice_
FAIL 1 relationships_iv_invoice_line_invoice_id__invoice_id__ref_iv_invoices_
SKIP relation chinook_sales.be_customer
  Got 1 result, configured to fail if != 0
Done. PASS=19 WARN=0 ERROR=2 SKIP=3 NO-OP=0 REUSED=0 TOTAL=24
```

**Say.** "The deployment says which rule was broken and how many rows break it, and it did not rebuild the customer view on top of the broken data. Denodo alone has no such test."

**Put it back.** Remove the line you added, save, and run the same command again. You must see `PASS=24` and `ERROR=0`. Do not go on before you see it.

Leave the terminal in `dbt/dbt_sales`: steps 2 to 4 happen in Design Studio, and step 5 comes back here.

## Step 2. Two areas: where we work, and what we publish

Nothing to run: the two areas were built in step 1.

**Show in Design Studio.** Side by side:

- `chinook_sales_staging`: the data source, the base views (`bv_`) and the views that only fix types and names (`stg_`).
- `chinook_sales`: three finished views, in folders `/30 Integration views` and `/40 Business Entities`.

**Say.** "Every data product is two databases. The first one is the workshop: the team changes it as it likes. The second one is the shop window: it is the only thing a consumer will ever see. Analytics has no workshop at all, because it owns no source: it only reads what the two others publish."

**Then say what is missing.** "Two areas exist, but nothing says yet who may enter which."

## Step 3. Roles: who may enter

**Say.** "Each product declares, in a few lines of its project, which roles may enter its databases. The deployment already created those roles. The security team now attaches people to them."

**Show in the editor** `governance/80_user_roles.vql`: six lines, one person, one role.

In the VQL Shell, as administrator, run `build/governance/80_user_roles.vql`. **You must see** seven commands `OK` (the `CONNECT DATABASE` and the six `GRANT ROLE`) and `#Errors: 0`.

**Check by hand**, in the private window: log in as each account below, open *Tools > VQL Shell*, pick the database, run the query, then sign out before the next account.

**1. `buyer_blue`**, database `chinook_music`:

```sql
SELECT track_id, track_title, cost_price FROM chinook_music_staging.bv_track;
```

**You must see** the error `The user does not have CONNECT privileges on the database 'chinook_music_staging'`.

**Say.** "The door works. A buyer cannot open the workshop."

**2. `rep_alice`**, then **3. `analyst_bob`**, database `chinook_sales`, the same query:

```sql
SELECT invoice_id, customer_name, email FROM iv_invoices ORDER BY invoice_id;
```

**You must see**, for both, the three invoices with their e-mails:

| invoice_id | customer_name | email |
|---|---|---|
| 1 | Alice Martin | alice@example.com |
| 2 | Bob Durand | bob@example.com |
| 3 | Chloe Petit | chloe@example.com |

**Say.** "But look inside. Alice should see the invoices of her two customers: she sees all three. The analyst should not see personal data: every e-mail is there. A role says who enters. It does not say what each person sees once inside."

## Step 4. Global Security Policies: what each person sees

**Say.** "Two teams, one point of contact. The product team says what the data is: it puts a tag next to the column, 'this is personal data'. The security team says what that means: one rule per tag. Here are the rules."

**Show in Design Studio.** Menu *Administration > Semantics and governance > Global security policies*: none of the five policies of the demo is there yet.

**Show in the editor** `governance/84_policies_pii.vql`: one rule, written on a tag and on roles, never on a view.

In the VQL Shell, as administrator, run the three policy files of `build/governance/`, in this order, each with `#Errors: 0`:

| File | The rules |
|---|---|
| `82_policies.vql` | the purchase cost, masked by default, shown to a buyer on their own labels only; a sales rep only sees their own customers |
| `84_policies_pii.vql` | the e-mail, masked for everyone except customer support |
| `86_policy_deny.vql` | the confidential sales detail, forbidden to the analyst |

**Show in Design Studio.** Refresh the same dialog: five policies. Open `p_mask_email_pii` and read it aloud: everyone except the role `customer_support`, on columns tagged `class_pii`, masked.

**Check by hand**, in the private window, the same query as in step 3 on `chinook_sales`:

```sql
SELECT invoice_id, customer_name, email FROM iv_invoices ORDER BY invoice_id;
```

| Account | You must see |
|---|---|
| `rep_alice` | two invoices only (1 Alice Martin, 2 Bob Durand), the e-mail empty (`NULL`) |
| `analyst_bob` | the three invoices, the e-mail empty |
| `support_sarah` | the three invoices, the e-mail in clear: the exception |

**Say.** "Same query, same views, nothing redeployed. Alice now sees her two customers, the e-mails are hidden from everyone except customer support."

**Then, as `buyer_blue`**, database `chinook_analytics`:

```sql
SELECT invoice_id, customer_name, track_title, label_name, cost_price FROM iv_sales ORDER BY invoice_id;
```

**You must see** the cost on the two Blue Note lines (`0.7`, `0.6`), empty on the Motown and Verve lines.

**Say.** "Analytics declared no tag and no rule. The cost was tagged in Music, where it is born, and the rule followed it into another database built by another team."

To replay the change from step 3 to step 4, run in the VQL Shell, as administrator, the five `DROP GLOBAL_SECURITY_POLICY` of the policy files (`p_cost_default_deny`, `p_buyer_cost_mask`, `p_salesrep_own_customers`, `p_mask_email_pii`, `p_deny_sales_analyst`): the tags, the roles and the users stay.

## Step 5. The day after

### A fourth data product

**Say.** "The system is right today. What does it cost tomorrow? The finance team wants a customer statement: invoice lines with the customer's e-mail and the purchase cost, the two most sensitive things we have, in one view."

**Show in the editor** the file `dbt/dbt_finance/dbt_project.yml`, section `security:`.

**Say.** "This is all the finance team wrote about security: eighteen lines that say which existing roles may enter. No tag. No rule. And the security team is not even in the room."

In the VQL Shell, as administrator, create its database:

```sql
CREATE DATABASE chinook_finance;
```

Then build it, from its folder, like the three others:

```bash
cd ../dbt_finance
dbt build --profiles-dir .. --target demo-odbc
```

**You must see** `Done. PASS=4 WARN=0 ERROR=0 SKIP=0 NO-OP=0 REUSED=0 TOTAL=4`.

**Check by hand**, in the private window, database `chinook_finance`:

```sql
SELECT invoice_id, customer_name, email, label_name, cost_price FROM iv_customer_statement ORDER BY invoice_id, label_name;
```

| Account | You must see |
|---|---|
| `analyst_bob` | four lines, the e-mail and the cost empty |
| `rep_alice` | three lines, her two customers only (Alice Martin, Bob Durand), the e-mail and the cost empty |
| `support_sarah` | four lines, the e-mail in clear, the cost empty |
| `buyer_blue` | no login: `Insufficient privileges to connect to the database 'chinook_finance'`, the finance team did not invite buyers |

**Say.** "A database that did not exist one minute ago, protected from its first second. Zero policy changed, zero tag declared. The fourth product cost the security team nothing, and so will the fortieth."

### Seeing what was changed by hand

**Say.** "Things also change outside the files. Somebody grants an access in a hurry and forgets it. Let me do exactly that."

In the VQL Shell of Design Studio, as administrator:

```sql
ALTER USER analyst_bob GRANT EXECUTE ON chinook_sales.iv_invoices;
```

**Prove the damage**, in the private window: as `analyst_bob`, database `chinook_sales`, the query of step 3:

```sql
SELECT invoice_id, customer_name, email FROM iv_invoices ORDER BY invoice_id;
```

**You must see** the three invoices with their e-mails in clear, as in step 3, before the rules.

**Say.** "The rule on personal data is still there, I did not touch it. But it is written for roles, and this right was given to a person, directly. A rule written for roles does not restrict it: Denodo documents it."

**Show in Design Studio where it hides.** *Administration > User management*: the list shows each account and its roles, and `analyst_bob` still only has `analyst`. Nothing looks wrong. Tick `analyst_bob`, click *Edit privileges*: every box is empty at database level. Click the pencil at the end of the `chinook_sales` line, type `iv_invoices` in the filter: there it is, *Execute* ticked, on the person.

**Say.** "Three clicks deep, on one person, among hundreds. That is why access always goes through a role: a role is in the project files, reviewed, and the rules know it. A right given by hand to a person is invisible to all of that."

**Put it back**, in the VQL Shell:

```sql
ALTER USER analyst_bob REVOKE EXECUTE ON chinook_sales.iv_invoices;
```

Run the query again as `analyst_bob`: the e-mails are empty again.

## Closing line

"One rule, written once, by the people responsible for it. Every team that publishes data only says what its data is. Everything is in files that are reviewed and can be replayed, and Denodo enforces it wherever the data goes."

## If something goes wrong

| What you see | What to do |
|---|---|
| `dbt` is not recognized as a command | The Python environment where dbt is installed is not active in this terminal |
| `30_users.vql` fails with `Error modifying user password` | Either the user already exists (run the teardown first), or `demo_users_password` in `dbt/profiles.yml` does not satisfy the server's password policy: fix it, then `--render` again |
| A file of `build/governance/` still contains `@DATA_DIR@` or `@PWD@` | It was loaded from `governance/` instead of `build/governance/` |
| Step 1 still fails after you removed the extra line | The file was not saved in the editor |
| `dbt build` answers `No dbt_project.yml found at expected path` | It was not run from a project folder: `cd dbt/dbt_music` (or `dbt_sales`, `dbt_analytics`) first |
| `80_user_roles.vql` or `82_policies.vql` fails on a role that does not exist | The three `dbt build` of step 1 have not been run: the roles are created by the build |
| Anything else | Start again from the reset: the whole sequence takes about seven minutes |

After the session, the teardown of the reset (`python run_demo.py --teardown`, from the folder of the repository) leaves the server as it was.
