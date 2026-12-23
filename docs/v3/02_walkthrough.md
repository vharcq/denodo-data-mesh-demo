# Ask the data mesh a question

**Two people ask an AI assistant the same question about the same data. Each gets the answer they are entitled to, and the assistant says what it cannot see.**

*Vincent Harcq (vincent.harcq@contraste.com), Contraste Europe*

## Summary

[Version 1](../v1/02_walkthrough.md) built governed data products on Denodo. [Version 2](../v2/02_walkthrough.md) declared, next to each view, the context an AI assistant needs, but could not show its effect: no language model was connected. This version connects one, through the Denodo MCP Server, and measures.

Two results matter.

- **The rules hold.** The assistant connects to Denodo as the person who asks. It obtained nothing that this person could not have read alone.
- **The context changes the answers.** Asked for the total margin, the assistant without context gave a wrong figure with confidence, five times out of five. With the context, it said that the figure was partial and why, five times out of five.

| What we asked | Without the context | With the context |
|---|---|---|
| Total margin, as a buyer: is the figure presented as incomplete? | 0 out of 5 | 5 out of 5 |
| Margin per label, as a buyer: is the empty margin explained? | 0 out of 5 | 5 out of 5 |
| Revenue per label, as a sales representative: does she get her own figures? | 0 out of 5 | 3 out of 5 |

## Two ideas to know first

**MCP.** The Model Context Protocol is an open standard that lets an AI assistant use an outside tool. The Denodo MCP Server is the tool here: it gives the assistant the list of the views, their schema, and the right to run a query.

**Whose rights?** The MCP Server has no account of its own on the data. It opens each connection with the login of the person who asks. The roles and policies of version 1 therefore apply without any change.

## Step 7. Ask in plain language

**The question: does an assistant respect the rules, and does it understand the data?**

Two existing accounts ask. **Alice** is a sales representative: she sees her own customers only, and never a purchase cost. **The Blue Note buyer** is in charge of one record label: they see all the sales, and the cost of their label only.

**What it adds**

- **One command.** It starts the MCP Server, asks the question as each account at the same time, shows the queries that were sent to Denodo, then the answers.
- **An assistant with nothing else in its hands.** It can use the Denodo tools, and no file, no other program and no instruction of the computer it runs on.
- **No key to obtain.** The assistant is the command line of Claude Code, with the login its user already has.
- **A door to the Data Marketplace.** The context lives there, and Denodo only lets in the users who may connect to its reference database. One small role opens that door to the existing accounts. It gives access to no data.

### Same question, two people

"What margin did we make on each record label?"

| | Alice, sales representative | The Blue Note buyer |
|---|---|---|
| Denodo's answer to the query | Refused | Three lines, two margins empty |
| What the assistant says | "I can't give you the margin per label." | Blue Note 1.87. Motown and Verve: "a security policy masks it for your user account, so it isn't zero" |

Nothing in the instructions given to the assistant mentions security. It reports what Denodo returned.

### Without the context, then with it

The assistant can read the description of the views in two places. In the Data Marketplace, it finds the context of version 2. In the Denodo server itself, it does not. The rest is identical, which makes a fair comparison. Each question was asked five times in each mode, because the answers of a language model vary.

**The total margin.** "How many invoices do we have, and what is our total margin?", asked by the buyer:

| | Without the context | With the context |
|---|---|---|
| Invoices | 3, correct | 3, correct |
| Margin | 1.87, "on 8.13 of revenue" | 1.87, on the lines whose cost is visible, worth 3.87 of revenue |
| Presented as | The total | Incomplete: the cost of 2 lines out of 4 is hidden |

The true total is 4.07. The figure 1.87 is the margin of Blue Note alone: the hidden costs simply dropped out of the sum. Without the context, the assistant even checked its result against a second view, which hides the same costs, and concluded that the two sources agreed.

**The revenue of a sales representative.** Alice is refused the totals over all customers. Without the context, the assistant stopped there every time. With it, three times out of five, it used the detailed view instead, gave Alice the revenue of her own customers, and said that this was probably not the total of the company.

**What we measured.** Thirty conversations: three questions, two modes, five times each. The masked figures never appeared in an answer, in either mode.

**What is still missing.** Two times out of five, the assistant ignored the advice and stopped at the refusal. A context informs a language model, it does not command it.

## What this means

- **Security and context do two different jobs.** The policies prevent a leak. They do not prevent a wrong conclusion, and hiding a value makes one more likely. The context is what repairs that.
- **Masking needs an explanation.** An empty value looks harmless. In a sum it disappears, and the result looks right.
- **The security team has nothing new to write.** The rules written for people apply to the assistant that works for them.
- **The mistake we expected did not happen.** Version 2 feared that an assistant would count the rows instead of the invoices. It never did, with or without the context: the description of the view was enough. Measure before you write.

## Limits, stated plainly

- Five attempts per case, one model (Claude Sonnet), one tiny dataset: this shows a direction, not a success rate.
- The assistant also declined, on its own, to work around a refusal. That is good manners, not a protection. What protects is Denodo.
- The questions, and the rows returned by Denodo, are sent to the provider of the language model. Here the data is fictitious. With real data, this has to be approved first.
- The demo sends a login and a password to the MCP Server, on the same machine. A real deployment would use single sign-on, which the server supports; we did not test it.
- Reading the context in the Data Marketplace needs Denodo 9.6, and the MCP Server of 30 November 2026 or later.

## To reproduce

| Repository | Content |
|---|---|
| [github.com/vharcq/denodo-data-mesh-demo](https://github.com/vharcq/denodo-data-mesh-demo) | The example. `assistant.py` connects the assistant to the MCP Server. The demo script of this version is `docs/v3/03_demo-script.md`. |
| [github.com/vharcq/dbt-denodo-extras](https://github.com/vharcq/dbt-denodo-extras) | The dbt macros, unchanged since version 1. |

Verified on Denodo Platform 9.6.1 with the Denodo MCP Server 20261221 and Claude Code 2.1.341.
