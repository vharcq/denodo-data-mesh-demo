# Context for AI, declared as code

**What Denodo 9.6 adds to a governed set of data products: the business context an AI assistant needs, declared next to the data and pushed by one command.**

*Vincent Harcq (vincent.harcq@contraste.com), Contraste Europe*

## Summary

The [first version of this walkthrough](../v1/02_walkthrough.md) built three governed data products on Denodo in five steps: a tested data model, a published area, roles, Global Security Policies, and a fourth product protected from its first deployment. This second version adds a sixth step, made possible by Denodo 9.6.

People no longer query data only by hand. They ask a question in plain language, and an assistant writes the query. The assistant sees the names of the columns and their descriptions. It does not know that an invoice takes several rows, that an empty cost means "hidden from you" and not "zero", or that another view answers the question better.

Denodo 9.6 lets the Data Marketplace send that knowledge to the assistant. This version declares it in the same files as the rest, with the same split of work between the governance team and the product teams.

| | Version 1 | Version 2 |
|---|---|---|
| Question added | Is it governed, and does it stay so? | Can an AI assistant use it correctly? |
| Denodo feature | Tags and Global Security Policies | Property groups included in the AI context |
| Denodo version | 9.4.7 | 9.6.1 for the AI context |
| Tags and policies | 5 and 5 | 6 and 6 |

Writing this context down had a second effect: it made us read our own views again, and we found that two of them gave protected figures away. Both are fixed in this version, and the second half of this paper explains them.

## Three ideas to know first

**AI assistant.** Here, a tool that turns a question in plain language into a query on Denodo. The one built into the Data Marketplace is called Assisted Query. It relies on a large language model (LLM), usually hosted by an outside provider.

**AI context.** Everything the assistant is told about the data before it writes the query: names, descriptions, tags, and since 9.6 the property groups that are marked for it.

**Property group.** A named set of extra fields that the Data Marketplace attaches to a view. A group has an option, *Include in AI context*. When it is on, its texts are sent to the assistant with the rest.

## Step 6. Context for AI: what an assistant must know

**The question: can an AI assistant use this data correctly?**

Take a simple question: "how many invoices do we have?" The sales view has one row per invoice line. It holds 4 rows for 3 invoices. A query that counts the rows answers 4, and nothing in the result says that it is wrong.

**What it adds**

- **A small, shared vocabulary.** The governance team declares which kinds of context exist, once, in one file. A product cannot invent another one: the deployment stops.
- **Texts written by the team that knows the data.** Each product fills them in next to its view, in the same file as its descriptions and its tags. They are reviewed with the rest of the change.
- **One command to publish them.** It creates the property group in the Data Marketplace, marks it for the AI context, attaches it to the views, writes the texts and reads them back.
- **An audit.** A text changed by hand in the Data Marketplace is reported.

The vocabulary has four entries. They are our choice, not a Denodo recommendation: each one answers a mistake that a description of a column does not prevent.

| Entry | What it says | On the sales view |
|---|---|---|
| Grain | What one row represents, and how to count | One row per invoice line: count the distinct invoices |
| Business rules | How the figures are calculated | Margin = quantity x (price - cost) |
| Caveats | What a value does not mean | An empty cost is hidden from the current user, it is not zero |
| Prefer instead | Which view answers better | For totals per label, use the sales per label view |

Six published views carry this context. In the Data Marketplace it appears in a tab of its own on the page of the view, so people read it too.

**Why the caveat matters.** Step 4 hides the purchase cost by returning it empty. A person who knows the rules understands it. An assistant may treat it as zero and announce a margin equal to the revenue. Governance and AI context therefore belong together: the more a view hides, the more it must explain what is hidden.

**What we measured.** The six contexts were pushed and read back identical. On the sales view, we checked that the texts stay in place when the view is rebuilt and when the Data Marketplace is synchronized again. We then replaced one caveat with a wrong sentence, outside the files: the audit named the view and the text, and the next push put the right one back.

**What is still missing.** We had no language model connected to our Data Marketplace. We measured that the context is stored and marked for the assistant, not that its answers are better.

## What writing it down revealed

To write "what this value does not mean", someone has to look at each view through the eyes of each user. That is how two leaks appeared. Both already existed in version 1.

### The margin gave the cost away

The sales per label view publishes a revenue and a margin. The revenue minus the margin is the purchase cost. Motown sold a single track: 1.29 minus 0.79 gives 0.50, its exact cost, to people from whom the cost is hidden everywhere else.

The rule on the cost did not reach the margin, because the margin is a new column, calculated from the cost. The fix is one tag on the margin, saying "this is a purchase cost too", and one tag on the label, so that a buyer keeps the margin of their own label.

### The totals gave the other customers away

A sales representative only sees the invoices of their own customers. Yet the same view showed them the revenue of all customers, and the invoice lines were published without their customer, so the rule could not filter them. With the prices of the catalogue, a representative could rebuild the revenue of everyone.

Two fixes were needed:

- **The invoice lines now carry their customer**, tagged as the others. The existing rule filters them, with no new rule.
- **The totals are refused to sales representatives.** Once the figures are added up, the customer is gone and nothing can be filtered. A sixth tag says "figures over all customers", and a sixth policy refuses it to that role.

The same queries, measured before and after the fixes:

| Account | View | Before | After |
|---|---|---|---|
| Buyer for Blue Note | Sales per label | The margin of all 3 labels | The margin of Blue Note only |
| Analyst | Sales per label | The margin of all 3 labels | Revenue visible, margin hidden |
| Customer support | Sales per label | The margin of all 3 labels | Revenue visible, margin hidden |
| Sales representative Alice | Sales per label | Revenue and margin of all customers | Refused |
| Sales representative Alice | Invoice lines | All 4 lines | The 3 lines of her own customers |

### What this corrects in version 1

Version 1 says that the rules follow the data, and that the Analytics product has nothing to declare. The first half holds: a tagged column stays protected in every database it goes through. The second half was too strong. **A product that only passes data on has nothing to declare. A product that calculates new figures from protected data must tag those figures.**

## What this means

- **For the teams that build data products:** four short texts per view, written once, by the people who know the data.
- **For the security team:** a view must be checked for what can be calculated from it, not only for the columns it shows. The check of this demo now does it, account by account.
- **For the organisation:** what is written for the assistant also serves the people who read the page of the view.
- **For Denodo:** the property group does the work. As with tags and policies, this approach only puts its content in files, so that it can be reviewed, repeated and audited.

## Limits, stated plainly

- The effect on the answers of an assistant was not measured: no language model was connected.
- The texts are sent to the provider of the language model. They must never contain a confidential value.
- The context informs the assistant, it does not protect anything. What a user may see is still decided by the roles and the policies.
- We attach the context to views. What concerns a single column stays in the description of that column.
- The AI context needs Denodo 9.6. The rest of the example, fixes included, does not use any feature of 9.6, but the fixes were only run on 9.6.1.
- The example is as small as in version 1: 7 tracks, 3 customers, 3 invoices.

## To reproduce

| Repository | Content |
|---|---|
| [github.com/vharcq/denodo-data-mesh-demo](https://github.com/vharcq/denodo-data-mesh-demo) | The example. The vocabulary is in `governance/40_ai_context.yml`, the texts are in the `_models.yml` file of each product. The demo script of this version is `docs/v2/03_demo-script.md`. |
| [github.com/vharcq/dbt-denodo-extras](https://github.com/vharcq/dbt-denodo-extras) | The dbt macros, unchanged since version 1. |

Verified on Denodo Platform 9.6.1 with dbt-core 1.12.8 and Denodo's official adapter `dbt-denodo` 1.1.1.
