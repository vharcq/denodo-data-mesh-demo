# Demo script, version 2

How to show, by hand and in front of an audience, what the [walkthrough of version 2](02_walkthrough.md) adds: the context for AI, and the two leaks it revealed. It follows on from the [demo script of version 1](../v1/03_demo-script.md), or stands alone after the reset below.

Rehearse it once before showing it to anyone. The outputs quoted here were captured on Denodo Platform 9.6.1.

## At a glance

| Step | Command | The point to make |
|---|---|---|
| Reset (before the audience arrives) | `python run_demo.py --all` | none |
| 6. The question that goes wrong | two queries in the VQL Shell | an assistant cannot guess what a row is |
| 6. The context, in the files | nothing to run | one vocabulary, written once; the texts live with the view |
| 6. The context, in Denodo | `python run_demo.py --context`, then the Data Marketplace | one command, and people read it too |
| 6. A text changed by hand | the pencil in the Data Marketplace, then the audit | what is in the files is what is true |
| The two leaks | three accounts in the VQL Shell | a calculated figure must be tagged too |

## Before you start

- The setup of the [README](../../README.md#setup) is done, and `marketplace_url` is filled in in `dbt/profiles.yml`.
- The Denodo server and its Data Marketplace are started, both in version 9.6 or later. Open the Data Marketplace once before the session: its first answer after a start is slow.
- One terminal, in the folder of this repository.
- One browser window with Design Studio and the Data Marketplace, both opened as an administrator.
- A second one, in private mode, for the demo accounts. Their password is `demo_users_password` in `dbt/profiles.yml`.

## Reset

```bash
python run_demo.py --all
```

It deploys everything, shows who sees what, and pushes the context. It can be run again on a server where the demo already exists. **You must see** `Done, no failure.` at the end.

**If you play version 1 first with the current files**, a few results differ from its script, because of the two fixes:

| In the script of version 1 | With the current files |
|---|---|
| Analytics: `PASS=8` | `PASS=10` |
| `--render` writes seven files | still seven: the vocabulary of the context is not a VQL file |
| Five policies in Design Studio | six: `p_deny_totals_salesrep` is new |
| "Analytics declared no tag and no rule" | no rule, but it tags what it calculates |
| Five `DROP GLOBAL_SECURITY_POLICY` to go back to step 3 | `python run_demo.py --drop-policies` drops the six |

## Step 6. Context for AI: what an assistant must know

### The question that goes wrong

**Say.** "People now ask their questions to an assistant, and the assistant writes the query. Let us be the assistant for a minute. The question is: how many invoices do we have?"

In the VQL Shell, as administrator, database `chinook_analytics`:

```sql
SELECT count(*) FROM iv_sales;
```

**You must see** `4`. Then:

```sql
SELECT count(DISTINCT invoice_id) FROM iv_sales;
```

**You must see** `3`.

**Say.** "Four rows, three invoices. The first query is valid, it is fast, and it is wrong. Nothing in the names of the columns says so. Somebody has to tell the assistant."

### The context, in the files

**Show in the editor** `governance/40_ai_context.yml`: four entries, *Grain*, *Business rules*, *Caveats*, *Prefer instead*.

**Say.** "The governance team decides which kinds of context exist. Four, the same for everyone. It is the same split as for the tags: a shared vocabulary on one side, the teams that know their data on the other."

**Show in the editor** `dbt/dbt_analytics/models/marts/_models.yml`, the block `ai_context:` of `iv_sales`. Read the *caveats* aloud: *"A NULL cost_price means that the cost is masked for the current user by a security policy, not that it is zero."*

**Say.** "This one comes straight from our security rules. We hide the cost by returning it empty. An assistant could read it as zero and announce a wonderful margin."

### The context, in Denodo

```bash
python run_demo.py --context
```

**You must see** one line for the group, one per view, and no failure:

```
  ok   property group 'AI context', included in the AI context
  ok   chinook_analytics.iv_sales: grain, business_rules, caveats, prefer_instead
  ok   chinook_analytics.agg_sales_by_label: grain, business_rules, caveats, prefer_instead
  ok   chinook_music.iv_catalog: grain, business_rules, caveats, prefer_instead
  ok   chinook_sales.iv_invoices: grain, caveats, prefer_instead
  ok   chinook_sales.iv_invoice_line: grain, business_rules, caveats, prefer_instead
  ok   chinook_sales.be_customer: grain, business_rules, caveats, prefer_instead
Done, no failure.
```

**Show in the Data Marketplace.** Open the view `iv_sales` of `chinook_analytics`, then its last tab, *AI context*: the four texts are there.

**Say.** "Denodo 9.6 sends this tab to the assistant with the description of the view. And a person who opens the page reads the same thing."

**Do not say** that the answers of the assistant are better: we have not measured it. If a language model is connected to your Data Marketplace, ask it the question of the invoices, and rehearse it first.

### A text changed by hand

**Show in the Data Marketplace.** On the same tab, click the pencil next to *Caveats*, replace the text with `A NULL cost_price means zero.` and save.

**Say.** "Somebody means well, and has just taught every assistant of the company something wrong."

```bash
python run_demo.py --audit
```

**You must see**, in the first part of the output, before the audit of each product:

```
AI context: chinook_analytics.iv_sales: caveats differs from the YAML
```

The whole audit takes about a minute and a half: keep talking.

**Put it back** with `python run_demo.py --context`. The right text is on the page again.

## The two leaks

**Say.** "Writing what a value means forces you to look at it. That is how we found two leaks in our own demo. The rules were right, and they were not enough."

In the private window, log in as each account, open *Tools > VQL Shell*, pick the database `chinook_analytics` and run:

```sql
SELECT label_name, revenue, margin FROM agg_sales_by_label ORDER BY label_name;
```

| Account | You must see |
|---|---|
| `buyer_blue` | the three revenues, the margin of Blue Note only (`1.87`) |
| `analyst_bob` | the three revenues, every margin empty |
| `rep_alice` | the error `The user does not have privileges to execute view 'agg_sales_by_label'` |

**Say, for the margin.** "Revenue minus margin is the purchase cost. Motown sold one track: 1.29 minus 0.79, the cost is 0.50. We hid the cost everywhere, and we published the subtraction. One tag on the margin closed it."

**Say, for Alice.** "Alice may only see her own customers. A total mixes hers with those of her colleagues, and nothing can be filtered in a total. So it is refused."

Then, as `rep_alice`, database `chinook_sales`:

```sql
SELECT line_id, invoice_id, customer_id, track_id, quantity FROM iv_invoice_line ORDER BY line_id;
```

**You must see** three lines, for customers 1 and 2 only.

**Say.** "This view used to be published without the customer, so the rule had nothing to filter on, and Alice could rebuild the total we refuse her. We added the column and its tag. The rule itself did not change."

To show the three accounts without logging in and out, `python run_demo.py --verify` prints them all.

## Closing line

"The rules decide what each person may see. The context says what it means. Both are written once, next to the data, and both are checked."

## If something goes wrong

| What you see | What to do |
|---|---|
| `Data Marketplace not reachable` | Its web container is not started, or it has just been: open it in the browser, wait for the home page, run the command again |
| `AI context not pushed: no marketplace_url` | Fill in `marketplace_url` in the JDBC target of `dbt/profiles.yml` |
| A view is `unknown to the Data Marketplace` | It has not been built: run `python run_demo.py --dbt` |
| `Field not found` on `scope_label` as a buyer | The view does not publish its label: rebuild with `python run_demo.py --dbt dbt_analytics` |

After the session, `python run_demo.py --teardown` removes everything, the property group included.
