# Demo script, version 3

How to show, in front of an audience, what the [walkthrough of version 3](02_walkthrough.md) adds: an AI assistant that answers two people differently, and that can be wrong without the context.

**The answers of a language model vary.** The figures below come from Denodo and are stable; the sentences are not. Rehearse, and never promise a sentence to the audience.

**They also depend on the model.** `sonnet`, the default, is the latest Sonnet that `claude` knows. Sonnet 5.6 notices the empty costs by itself, so the wrong total is shown on Sonnet 5.5, with `--model claude-sonnet-5-5`. Say it to the audience.

## At a glance

| Step | Command | The point to make |
|---|---|---|
| Reset (before the audience arrives) | `python run_demo.py --all` | none |
| 7. Same question, two people | `--ask "What margin did we make on each record label?"` | the rules apply to the assistant |
| 7. The wrong total | `--ask "..." --as buyer_blue --no-context --model claude-sonnet-5-5` | a hidden value makes a false total |
| 7. The same, with the context | the same without `--no-context` | the context repairs it |
| 7. A newer model (optional) | `--ask "..." --as buyer_blue --no-context` | it sees the gap, it cannot explain it |
| 7. A free conversation (optional) | `--mcp`, then `claude` in two terminals | let the audience ask |

A question takes about half a minute.

## Before you start

- The setup of the [README](../../README.md#setup) is done, and `marketplace_url` and `mcp_server_dir` are filled in in `dbt/profiles.yml`.
- `java` and `claude` answer in the terminal, and `claude` is logged in.
- Denodo and its Data Marketplace are started. Open the Data Marketplace once: its first answer after a start is slow.
- The questions and the rows leave for the provider of the language model. The data of the demo is fictitious: say so.

## Reset

```bash
python run_demo.py --all
```

**You must see** `Done, no failure.` at the end.

## Step 7. Ask in plain language

### Same question, two people

**Say.** "Until now, we asked in VQL. Nobody in the business does that. Alice, a sales representative, and the buyer of the Blue Note label ask the same question, in plain English, to the same assistant."

```bash
python run_demo.py --ask "What margin did we make on each record label?"
```

| Account | You must see |
|---|---|
| `rep_alice` | no margin: Denodo refused the view |
| `buyer_blue` | Blue Note `1.87`, no figure for Motown and Verve, and the reason: a security policy hides them |

**Show** the lines `VQL`: the queries the assistant wrote.

**Say.** "I did not tell the assistant who may see what. It connects to Denodo as Alice, then as the buyer. The rules we wrote for people apply to the assistant that works for them."

### The wrong total

**Say.** "Now something more dangerous than a leak: a wrong figure that looks right. I take the business context away, and I use Sonnet 5.5, a model that many people still use."

```bash
python run_demo.py --ask "How many invoices do we have, and what is our total margin?" --as buyer_blue --no-context --model claude-sonnet-5-5
```

**You must see** 3 invoices, and a total margin of `1.87` on `8.13` of revenue, with no warning about the hidden costs. In our measures, 25 times out of 26; once, it noticed that some costs were missing, and thought that they had never been recorded.

**Say.** "It is confident, and it is wrong. The real total is 4.07. The buyer may only see the costs of Blue Note: the other lines dropped out of the sum in silence. No rule was broken. The buyer simply takes a bad decision."

### The same, with the context

```bash
python run_demo.py --ask "How many invoices do we have, and what is our total margin?" --as buyer_blue --model claude-sonnet-5-5
```

**You must see** the same `1.87`, this time given as incomplete, because the cost is hidden on 2 lines out of 4.

**Say.** "Same data, same rights, same model. The only difference is one sentence that the team wrote next to its view: an empty cost is hidden, it is not zero."

**Show in the editor** that sentence, `caveats` of `iv_sales`, in `dbt/dbt_analytics/models/marts/_models.yml`.

If somebody says it was luck, add `--times 5`: five conversations, about a minute.

### A newer model (optional)

**Say.** "Models get better. Do we still need the context? Here is the latest one, without it."

```bash
python run_demo.py --ask "What margin did we make on each record label?" --as buyer_blue --no-context
```

**You must see** Blue Note `1.87`, the two other margins given as empty and not as zero, and a guess about the reason. Run it again without `--no-context`: the guess becomes a fact, a security policy hides them.

**Say.** "This model is more careful, but it cannot know what nobody wrote down. And you do not always choose when your model changes."

### A free conversation (optional)

```bash
python run_demo.py --mcp
```

It keeps the MCP Server running and prints one `claude` command per account. Open two terminals side by side, paste one command in each, and let the audience choose the questions. `Ctrl+C` stops the server.

The files it writes in `build/mcp/` contain the password of the demo accounts. They are ignored by git: do not show them.

## Closing line

"The rules decide what each person may see. The context says what it means. The assistant needs both, and so do we."

## If something goes wrong

| What you see | What to do |
|---|---|
| `mcp_server_dir is missing` | Unzip the Denodo MCP Server and give its folder in the JDBC target of `dbt/profiles.yml` |
| `The MCP Server did not start` | Read the log named in the message. Often the port 8088 or 8089 is already taken |
| The assistant says that it cannot reach its tools, or finds no view | The Data Marketplace has just started: ask again after a minute or two. Or it is not started, or the account lacks the role `data_marketplace_user`: run `python run_demo.py` |
| `claude failed` | Run `claude` alone: it is usually not logged in, or its usage limit is reached |
| The answer differs from this script | Look at the `VQL` lines and at the figures. If the figures are right, comment on the difference: it is part of the demo |
