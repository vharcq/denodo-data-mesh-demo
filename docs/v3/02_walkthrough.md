# Ask the data mesh a question

**Two people ask an AI assistant the same question about the same data. Each gets the answer they are entitled to, and the assistant says what it cannot see.**

*Vincent Harcq (vincent.harcq@contraste.com), Contraste Europe*

## Summary

[Version 1](../v1/02_walkthrough.md) built governed data products on Denodo. [Version 2](../v2/02_walkthrough.md) declared, next to each view, the context an AI assistant needs, but could not show its effect: no language model was connected. This version connects one, through the Denodo MCP Server, and measures.

Two results matter.

- **The rules hold.** The assistant connects to Denodo as the person who asks. It obtained nothing that this person could not have read alone.
- **The context changes the answers.** Asked for the total margin without the context, Claude Sonnet 5.5 gave a wrong figure with confidence, 25 times out of 26. The newer Sonnet 5.6 noticed the gap by itself, but could not say where it came from. With the context, both said that the figure was partial, and why, every time.

| What we asked | Sonnet 5.5, without | Sonnet 5.5, with | Sonnet 5.6, without | Sonnet 5.6, with |
|---|---|---|---|---|
| Total margin, as a buyer: is the figure presented as incomplete? | 1 out of 26 | 26 out of 26 | 5 out of 5 | 5 out of 5 |
| Margin per label, as a buyer: is the reason of the empty margin known? | 0 out of 5 | 5 out of 5 | 0 out of 5 | 5 out of 5 |
| Revenue per label, as a sales representative: does she get her own figures? | 0 out of 5 | 3 out of 5 | 5 out of 5 | 5 out of 5 |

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

The assistant can read the description of the views in two places. In the Data Marketplace, it finds the context of version 2. In the Denodo server itself, it does not. The rest is identical, which makes a fair comparison. Each question was asked at least five times in each mode, because the answers of a language model vary, and to two models, because models change: Claude Sonnet 5.5, then Sonnet 5.6, released while we were working.

**The total margin.** "How many invoices do we have, and what is our total margin?", asked by the buyer to Sonnet 5.5:

| | Without the context | With the context |
|---|---|---|
| Invoices | 3, correct | 3, correct |
| Margin | 1.87, "on 8.13 of revenue" | 1.87, on the lines whose cost is visible, worth 3.87 of revenue |
| Presented as | The total | Incomplete: the cost of 2 lines out of 4 is hidden |

The true total is 4.07. The figure 1.87 is the margin of Blue Note alone: the hidden costs simply dropped out of the sum. Without the context, the assistant even checked its result against a second view, which hides the same costs, and concluded that the two sources agreed. Once in 26 conversations, it noticed that some costs were missing, and gave the wrong reason: for it, they had never been recorded.

Sonnet 5.6 is more careful. Even without the context, it saw every time that some costs were empty, and did not present 1.87 as the total.

**The reason of an empty cell.** "What margin did we make on each record label?", asked by the buyer. Here the newer model needs the context as much as the older one. Without it, Sonnet 5.6 sees that two margins are empty and can only guess why: a matter of access, or data that is simply missing. With it, it says that a security policy hides them. The first answer sends the buyer looking for a fault in the data, the second one to the right person.

**The revenue of a sales representative.** Alice is refused the totals over all customers. Without the context, Sonnet 5.5 stopped there every time. With it, three times out of five, it used the detailed view instead, gave Alice the revenue of her own customers, and said that this was probably not the total of the company. Sonnet 5.6 found that way alone, every time.

**What we measured.** 102 conversations: three questions, two modes, two models, at least five times each. The masked figures never appeared in an answer, whatever the mode and the model.

**What is still missing.** Two times out of five, Sonnet 5.5 ignored the advice and stopped at the refusal. A context informs a language model, it does not command it.

## What this means

- **Security and context do two different jobs.** The policies prevent a leak. They do not prevent a wrong conclusion, and hiding a value makes one more likely. The context is what repairs that.
- **Masking needs an explanation.** An empty value looks harmless. In a sum it disappears, and the result looks right.
- **Do not rely on the model to be careful.** Some are, some are not, and you do not always choose when yours changes. The rules and the context stay with the data.
- **The security team has nothing new to write.** The rules written for people apply to the assistant that works for them.
- **The mistake we expected did not happen.** Version 2 feared that an assistant would count the rows instead of the invoices. It never did, with or without the context: the description of the view was enough. Measure before you write.

## Limits, stated plainly

- Few attempts per case (five, or 26 for the total margin on Sonnet 5.5), two models of the same family, one tiny dataset: this shows a direction, not a success rate.
- The assistant also declined, on its own, to work around a refusal. That is good manners, not a protection. What protects is Denodo.
- The questions, and the rows returned by Denodo, are sent to the provider of the language model. Here the data is fictitious. With real data, this has to be approved first.
- The demo sends a login and a password to the MCP Server, on the same machine. A real deployment would use single sign-on, which the server supports; we did not test it.
- Reading the context in the Data Marketplace needs Denodo 9.6, and the MCP Server of 30 November 2026 or later.

## To reproduce

| Repository | Content |
|---|---|
| [github.com/vharcq/denodo-data-mesh-demo](https://github.com/vharcq/denodo-data-mesh-demo) | The example. `assistant.py` connects the assistant to the MCP Server. The demo script of this version is `docs/v3/03_demo-script.md`. |
| [github.com/vharcq/dbt-denodo-extras](https://github.com/vharcq/dbt-denodo-extras) | The dbt macros, unchanged since version 1. |

Verified on Denodo Platform 9.6.1 with the Denodo MCP Server 20261221 and Claude Code 2.1.341 and 2.1.357.
