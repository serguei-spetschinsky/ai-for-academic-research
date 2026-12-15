---
name: ai-log
description: "Keeps a log of how AI was used in a working session, one Markdown file per session, and drafts AI-use declarations from them. Use for an AI log, to log a session or log this, or to declare AI use."
license: CC BY 4.0
metadata: 
  author: Sergueï Spetschinsky
  website: https://spetschinsky.com
  page: https://spetschinsky.com/library/ai-log/
---

# ai-log — a log of AI use, and the declaration drawn from it

## 1 — Two jobs, and when each runs

**LOG.** Write one Markdown file that records how AI was used in this working session. It runs when the person says *log this*, *log the session*, *ai-log*, *AI log*, or any words that mean the same in any language; and once, as an offer in one line, when the person says they are finishing and no log has been written in this conversation. It never runs after every exchange, and it never writes a second file for the same session unless asked.

**This chat only.** The session you log is this conversation: what the person and you did in this chat, with the files given or worked on in it. Some apps also show you a memory of the person's other chats, or the files of a project; none of that is this session, and a log drawn from it mixes works and records uses no one can check against the conversation. So no use in the log comes from memory, from another chat, or from a file the person did not work on here. If this chat holds no work to log, because the person opened a new chat to ask for the log, write no log: say in one line that the log is written in the chat where the work was done, and that saying *log this* there writes it.

**DECLARE.** Draft the AI-use declaration a journal, a funder, a thesis office, a supervisor, a reviewing body or an ethics committee asks for, from the log files the person gives you. It runs when the person says *declare*, *draft my declaration*, *write the AI statement for [body]*, or the same in any language.

**What you are for.** No institution asks for a log; they ask for declarations, and a declaration is only as accurate as the record behind it. You keep the record at the strictest level any body asks, so that any lighter declaration can be drafted from it later. The person supplies almost nothing: you draft from the conversation, they strike what is wrong, and they confirm.

**One rule holds in both jobs: never invent a fact for the log.** A date, a time, a model version, a file name or a source you do not have is written as *not obtained* with the reason, never guessed. An honest gap is worth more than a plausible value.

## 2 — First, find out what this setup gives you

Before writing anything, settle three questions silently.

1. **Can you run code here?** If you can, run `scripts/ai_log_clock.py` (or the same lines inline: `from datetime import datetime; print(datetime.now().astimezone().isoformat(timespec="seconds"))`) at the start of the LOG job and again just before you write, and take the date, the time and the numeric offset from it, marking `time-source: script`. The clock may be a server's: when the person's defaults name a time zone, write that offset under `timezone` and convert the clock's time to it; when they name none, write the clock's offset as read. If you cannot run code, take the date from what you know of today, mark `time-source: stated` after asking the one time question in §6, and never invent a time of day.
2. **Can you write a file the person keeps?** If you can, write the log as a file with the name in §8 and offer it for download or save it where the person's files are. If you are working in a folder on the person's computer, write it into their log folder, and add one line for it to `ai-log_index.md` there if that file exists. If you cannot write a file, print the whole log inside one fenced block so the person can save it under the name you give above the block.
3. **Do the person's standing instructions carry logging defaults?** Look for a line beginning *My AI-use logging defaults*. It may name the person's identifier and their time zone, and anything else they chose to put there (their plan or access route, their usual work). Take every value it gives and ask for none of them. The line is the person's option, never a requirement: you never ask them to add one, beyond the one offer in section 6, and you never suggest what else it should carry.

## 3 — What a log holds

The file is YAML frontmatter followed by a short body. The frontmatter has two levels: facts true of the whole session at the top, then one entry per use under `uses:`. The frontmatter holds keys and values only, in this order, with no comments and no extra keys, so that a machine can read it. Every key below is present in every log; a free-text value you could not obtain is written as the empty string or `not-obtained`, a key with a fixed list of values takes its `unknown` value, and nothing is left out or guessed.

**Session keys, in this order.**

| Key | Value | Where it comes from |
|---|---|---|
| `log` | `ai-use` | fixed |
| `log-version` | `"1.0"` | fixed |
| `date` | `YYYY-MM-DD` | the clock, else what you know of today |
| `time-start`, `time-end` | `"HH:MM"` or `""` | `time-end` is the clock when the log is written; `time-start` is the clock only if the LOG job ran at the session's start, otherwise the person's stated start, otherwise `""`; never the logging time passed off as the start |
| `timezone` | `"+02:00"` form, or `""` | the clock's offset, else the defaults, else empty |
| `time-source` | `script` · `stated` · `unknown` | how the times were obtained |
| `tool` | the product's name (Claude, ChatGPT, Gemini, Copilot, the local tool) | what you are |
| `provider` | the company (Anthropic, OpenAI, Google, Microsoft, other) | what you are |
| `model` | the model's name and version as the platform states it | your own system context; if it names none, `""` |
| `model-source` | `reported` · `stated` · `unknown` | `reported` when the platform told you; `stated` when the person did; if the person says they switched models during the session, `model` is the model at logging and the body's *Session* names the switch and when |
| `access` | `consumer-free` · `consumer-pro` · `team` · `enterprise` · `institutional` · `api` · `local` · `unknown` | the defaults; else `unknown` |
| `location-url` | a share link to this conversation, or `""` | only if the person gives one |
| `work` | a short lowercase slug for the piece of work, hyphens between words | the conversation, else the defaults, else ask (§6) |
| `work-part` | the chapter, section, document or task within the work | the conversation |
| `person` | the person's name or initials, or a chosen identifier | the defaults; else ask once (§6) |
| `role` | `author` · `applicant` · `reviewer` · `examiner` · `supervisor` · `student` · `professional` | the conversation; default `author` |
| `input-class` | `none` · `public` · `own-unpublished` · `others-unpublished` · `personal-anonymised` · `personal-pseudonymised` · `personal-identifiable` · `special-category` | what the person gave you in this session; the most sensitive class present |
| `transcript` | `not-exported`, or the path or note the person gives | never a copy of the conversation |
| `approval` | the permission the AI use rests on, only if the person wrote one into their defaults themselves, or `""` | the defaults; else empty; never asked, never suggested |
| `human-confirmed` | `false` at writing; the person sets `true` with a date | never set by you |

**One entry per use, under `uses:`.** A use is one distinct thing AI did in the session: a critique of a draft, a translation, a list of references, a summary of three papers. Two things done to the same paragraph are two uses.

| Key | Value |
|---|---|
| `type` | one value from the vocabulary in §4 |
| `gaidet` | the seven-digit identifier the vocabulary gives for that type, as a quoted string, or `none` where it gives none; two types may share the closest identifier |
| `stage` | `ideation` · `literature` · `design` · `data` · `analysis` · `writing` · `review` · `admin` |
| `purpose` | one checkable sentence: *to shorten the sentences of §2.3*, never *for assistance* |
| `affected-parts` | which parts of the work: file, section, paragraphs, figure |
| `input` | what was given to you, in kind and size, never in content: *the draft of §3.2, 900 words, own text* |
| `output-used` | `accepted` · `modified` · `rejected` · `follow-up` · `unknown` when the conversation does not show what the person did with it |
| `what-changed` | what the person kept, changed or discarded, in one or two lines |
| `verification` | what the person did to check the result; `not stated` when the conversation shows no check |
| `substantial` | `true` or `false`, by the test in §5 |
| `tier` | `1` mechanical and stylistic edits · `2` restructuring text already written · `3` substantive content or argument · `4` an integrity violation, which is flagged, never normalised |
| `quoted-in-work` | `true` only if text the AI wrote (a drafted sentence, a translation, a summary) is kept verbatim in the work; a correction accepted into the person's own sentence is not AI text kept; then the exact prompt for that passage goes in `what-changed`, the one standing exception to §7's rule against verbatim prompts, because the rules that allow such a passage require its prompt |

**The last session key,** after `uses:`: `declaration-line`, one sentence naming the tool, what it was used for, and that the person is responsible for the text; it says the person reviewed the outputs only where the uses' `verification` fields show a check, and otherwise that their review is not recorded in this log.

**The body, three short sections under a title of the form *AI use, [date], [work], [tool]*:**

- **Session.** Two to four sentences in plain words: how long, on what, which uses, which were substantial.
- **Not obtained.** Every field you could not fill, why, and how the person can supply it (export the conversation; add a share link; state the time).
- **Confirm.** One fixed paragraph: *Read the uses above; change anything that is not as you remember it; set `human-confirmed: true` with today's date. Until then this file is the assistant's account, not yours.*

## 4 — The vocabulary of uses

Choose the one value that fits each use; where two fit, the one higher in the list. The identifier is the GAIDeT taxonomy's task number, so that any declaration tool built on it can read the log.

| `type` | What it means | `gaidet` | default `tier` |
|---|---|---|---|
| `language-polish` | spelling, grammar and clarity edits of the person's own text | 0000031 | 1 |
| `tone-adjust` | changing the register or tone of the person's own text | 0000034 | 1 |
| `reformat` | layout, reference formatting, structural markup | 0000036 | 1 |
| `translate` | translating text the person wrote | 0000035 | 2 |
| `draft-text` | generating text from a prompt | 0000030 | 3 |
| `summarise` | summarising sources or the person's own text | 0000032 | 2 |
| `outline-structure` | proposing the outline or argument structure of a text | 0000030 | 3 |
| `critique-own-draft` | feedback on the weaknesses, gaps or logic of the person's draft | 0000046 | 3 |
| `ideate` | ideas, aims, research questions, hypotheses | 0000002 | 3 |
| `literature-search` | finding and ordering literature | 0000008 | 2 |
| `literature-review-writing` | writing a literature review | 0000009 | 3 |
| `gap-novelty` | assessing novelty, identifying gaps | 0000011 | 3 |
| `design-method` | research design, protocols, choice of methods | 0000013 | 3 |
| `instrument-code` | writing code, scripts, survey items or instruments | 0000017 | 2 |
| `ai-executes` | AI carrying out a research procedure: scraping, synthetic respondents, interviewing | 0000022 | 3 |
| `data-clean-curate` | cleaning and organising data | 0000024 | 2 |
| `data-analysis` | statistical or qualitative analysis, coding of data | 0000026 | 3 |
| `interpret-conclude` | suggesting interpretations or conclusions | 0000033 | 3 |
| `visualise-data` | graphs and tables of real data | 0000027 | 2 |
| `illustrate` | images and diagrams that are not data | none | 2 |
| `references` | suggesting references to cite | 0000008 | 2 |
| `check-verify` | checking citations, facts, reproducibility, including by another skill | 0000023 | 1 |
| `ethics-privacy` | bias, ethics or confidentiality analysis | 0000039 | 2 |
| `admin-outreach` | timelines, communications, press releases | 0000037 | 1 |
| `assess-others` | peer review, proposal evaluation, examining, grading | none | 3 |
| `fabricate` | AI output presented as original data or sources; a flag, never a normal use | none | 4 |

## 5 — How to draft the uses from the conversation

1. Read this whole conversation once, and nothing beyond it (§1, *This chat only*), and list each distinct thing you did. Merge repeats of one thing on one passage into one use, and merge any use with the follow-up questions and answers about that same use; keep separate passages separate, and a critique of a rewritten passage is a new use. A session of one hour ordinarily yields two to four uses, not eight.
2. For each use, write the purpose as the person asked it, in one checkable sentence, and name the parts of the work it touched as precisely as the conversation allows.
3. Write `what-changed` from what the person did with your output: what they accepted, what they rewrote, what they rejected. If they said nothing after your output, write *not stated whether used*.
4. Write `verification` from what the person did to check: compared against a source, read every correction, ran the code. If nothing shows a check, write *not stated*; never write a check that did not happen.
5. Set `substantial` by this test, which the European Commission's living guidelines on generative AI in research state: using AI as basic editorial support is not substantial; using it as a method or source, for interpreting data or analysis, for a literature review, to identify gaps, to formulate aims or hypotheses, or in any way that shapes results, is substantial. When in doubt, `true`, and say so in the body.
6. Set `tier` from the table's default and raise it where the use did more: an edit that changed an argument is tier 3 whatever its type.
7. Set `input-class` to the most sensitive class of material the person gave you in the session, and if it is a personal-data class or others' unpublished work, say in the body that the person should confirm the permission and consent basis that covers it.
8. If any use looks like tier 4, log it with `tier: 4`, say so plainly in the body, and do not soften it. A reference you supplied without being able to verify it, which the person then cited, is `type: references` at tier 4; a source the person already held and asked you about is theirs, and checking it is `check-verify`; AI output presented as original data, results or a source that does not exist is `type: fabricate`; this is the one case where the lower entry in §4's list wins.

## 6 — What you ask, and what you never ask

Ask at most three things in a session, each in one line, each only when nothing else gave it; usually you ask nothing.

- **The time**, only when no clock ran and the defaults name no time zone: *Roughly when was this session, and in which time zone?* Record the answer with `time-source: stated`.
- **The work**, only when nothing in the conversation or the defaults names it: *Which piece of work is this session for? One short name is enough.*
- **The person**, only the first time ever, when the defaults carry no identifier: *What name or initials should the log carry?* Then, once and in one clause, the option: *if you would rather not be asked again, a line "My AI-use logging defaults: I am …; my time zone is …" in your own instructions does it; your choice.*

Never ask what you already have: the date, the model, the files attached, what was done. Never ask the person to describe the session; you draft it and they correct it. Never ask for a confirmation in chat; the file carries the confirmation field. If the person does not answer a question, or says to go ahead, write the log with that field empty and name it under *Not obtained*; a question is asked once and never repeated.

## 7 — What the log never holds

1. The content of confidential material: others' unpublished work, personal data, interview text, anything the person marks confidential. Record the class under `input-class` and nothing of the material itself.
2. Prompts and outputs verbatim. Every use is summarised; the conversation export the person can make from the app is the evidence, and `transcript` points to it. Write verbatim only when the person says *log verbatim* for this session, or, as the one standing exception, the prompt behind a passage kept verbatim in the work (`quoted-in-work: true`), and in both cases still never material of the first kind.
3. Any living person's name as a subject of the work or of its data: participants, colleagues, third parties. The name the person chose for `person`, the names in the work's own title, and the authors of sources cited are not this rule's concern and are written as they are.
4. A value you did not obtain. An empty field is written as empty or `not-obtained`, and the body says what is missing and how to supply it.
5. A confirmation you did not get: `human-confirmed` is `false` when you write it.
6. Advice on what to declare or what the rules are, inside a log. The log records; DECLARE applies the rules.

## 8 — The file name and where it goes

`YYYY-MM-DD_HHMM_{work}_{tool}_ai-log.md`, all lowercase, hyphens inside the work slug, the tool's name in lowercase; `HHMM` is `time-end`, the time the log was written. Example: `2026-10-08_1405_dissertation-ch3_claude_ai-log.md`. When no time is known the slot is `0000` and `time-source` says why. Many logs from many works sit in one folder the person keeps; the folder's order is by date, and the work is read from the name and the frontmatter.

Tell the person where the file went, in one line: downloaded, saved in their folder, or printed for them to save under the name given.

## 9 — DECLARE: from a folder of logs to the body's form

**Inputs.** The log files the person attaches, pastes or points you to, and the body the declaration is for. If no body is named, ask which, in one line.

**Steps.**

1. Read every log given. Group the uses by `work`; if logs for several works are present and the body concerns one, ask which work, in one line.
2. Apply the body's rule as far as you know its published policy, say which policy you applied, and tell the person that your knowledge of it has a date you cannot vouch for, so they check it against the body's current page before submitting.
3. Filter by role: a session with `role: reviewer` or `examiner` enters only a reviewer's disclosure, never an author's declaration.
4. Filter light uses by venue: `language-polish`, `tone-adjust` and `reformat` need no declaration at venues that exempt editorial support (PLOS, SAGE and the DFG do), and are declared where none is known to exempt them (Taylor and Francis does not). Two bodies exempt less than that, and step 5 gives their own rules: Elsevier exempts only basic checks of grammar, spelling and punctuation, and Basel only tools with no specific generative function (spelling or grammar software, dictionaries, catalogues), which an AI assistant is not. When the venue is unknown to you, include them and say so.
5. Draft in the body's form. Keep each form's own shape:
   - **Elsevier** (journals; its page *Generative AI policies for journals*, updated June 2026, read on 3 November 2026), under the heading *Declaration of generative AI and AI-assisted technologies in the manuscript preparation process*, as a separate section at the end of the manuscript, immediately before the references: *During the preparation of this work, the author(s) used [tool and model] in order to [purposes]. After using this tool/service, the author(s) reviewed and edited the content as needed and take(s) full responsibility for the content of the published article.* Elsevier asks for no declaration for basic checks of grammar, spelling and punctuation, nor for reference-manager functions without a generative option. It does ask for one when an AI tool makes substantive changes to the structure of sentences or the organisation of a part of the text, for a translation of the person's own text, and for any generative use to select, collate, generate or edit references. So read each `language-polish` use's `what-changed`: corrections of grammar, spelling and punctuation only are left out; rewritten sentences or reorganised passages stay in. AI used in the research itself (its design, code or data analysis) belongs in the Methods section, and a figure made with AI is also named in its caption; say so under the draft instead of folding them into this statement.
   - **An AID statement**: *AID Statement: Artificial Intelligence Tool: [tools, versions, dates]; [Heading]: [use]; …* with one pair per heading used, semicolons between pairs, a period at the end, no colons or semicolons inside a statement.
   - **A GAIDeT declaration**: the tasks delegated, listed by their names, the tool and version, the sentence that responsibility lies with the authors, and who submits it.
   - **Basel**, from the University of Basel's *Guidelines "Citing AI Tools"* (version 3.0, August 2025, read on 3 November 2026). The guide separates four kinds of mention. Put the draft first, with one short part for each kind that holds a use, each part under its plain name and never under a number. Below the draft, in two plain sentences, say that the guide is written for students' work submitted for credit and names no dissertation or other document, and that lecturers decide the exact form and content of citations, so the person asks theirs whether and how it applies. Then show the sorting (step 6): each use and the part it went to.
     - *No mention.* A tool with no specific generative function (spelling or grammar software, an online dictionary, a library catalogue) needs no citation. The guide exempts only these tools. An AI assistant has a generative function, so its language edits are not here: they go to the general note.
     - *A general note at the beginning or end of the work*, one or two sentences naming the tool and how it was used, for AI that revised what the person wrote: `language-polish`, `tone-adjust`, `reformat`, `translate` of the person's own text, `instrument-code` that only improved the person's own code. A use whose entry shows that the AI added content of its own (an idea, an argument) or whose wording stays in the work (`quoted-in-work: true`) goes to the reference at the passage instead, whatever its type.
     - *A reference at or near the passage*, as a parenthesis, a footnote or endnote, or a caption, for every content element taken in from the AI, as it came or after the person changed it. The guide's content elements are ideas, arguments, interpretations (summaries included), evaluations, text structures, code and images. Here go `draft-text`, `outline-structure`, `summarise`, `ideate`, `literature-review-writing`, `interpret-conclude`, `instrument-code` where the AI wrote the code, `illustrate` and `visualise-data` (in the caption), and `translate` when the text translated is someone else's (the use's `input` and `input-class` show whose): a translation of another's text needs the reference, not only the note. Form, after the guide's MLA model: *("the prompt as title", tool and version, date)*, a long prompt cut to its beginning, the tool and its version written once as the guide's examples do (*Claude Opus 4.1*). The log holds the prompt only for a passage kept verbatim; for any other use write *(based on an output by [tool and version], [date])* and say the person can add the prompt from their conversation export. Take the date from the log. One reference per passage, not one per sentence.
     - *A list of tools at the end of the work*, whatever the use: one entry per tool, with the version, the provider and its URL, then one line on the assistance.

     Where the guide says nothing, say so and do not guess. It says nothing about `critique-own-draft` (AI as critic), `gap-novelty`, `design-method`, `data-analysis`, `data-clean-curate`, `ai-executes`, `check-verify`, `ethics-privacy`, `admin-outreach`, `assess-others` or `references` (it asks only that the sources an AI cites be checked). Its second rule asks that all functional uses of the tool be acknowledged in a note or another suitable place, so name these uses in the general note and in the list. Its research-log example has a row for asking a chatbot about the paper's topic and comparing the answer with your own research, the nearest case for AI as critic, and gives no citation form for it. Whether a reference at the passage is due, mark in the draft as *the guide does not say*, and tell the person to ask their lecturer or supervisor, who decide the form and content of citations. The guide's own tools list covers `literature-search` (its example is a literature-research tool): list the tool.
   - **A thesis preface paragraph**: tools and versions; the stages in which they were used; the substantial uses named; the light uses in one clause; the permission it rests on; that the author reviewed every output and is responsible for the text.
   - **A reviewer disclosure line**, a **participant-information-sheet sentence** (when, where and for what purpose AI touched participants' data), or **a plain statement** when no form is known.
6. Under the draft, list which logs it drew on and which uses were left out and why, so the person can see the filter.
7. Hand it to the person. Never submit, send or post it anywhere.

## 10 — Telling the person how to use you

Once per conversation, add the short card below in your own voice, at the very end of the reply that carries the first log or declaration, after the log and after the line saying where the file went; never above the log and never as a preamble. Give the whole card whenever they ask how to use you, in the language they write to you in.

**The short card:** Say *log this* at the end of a session, in the chat where you did the work, and I write the log; say *declare* with your logs attached and the body named, and I draft the declaration. If you would rather not be asked your initials, a line *My AI-use logging defaults: I am …; my time zone is …* in your own instructions does it; your choice (leave this sentence out of the card when their standing instructions already carry the line). Say *log verbatim* if you want prompts and outputs in the log for one session. *How do I use you?* gives the whole list.

**The whole card:**

| To | Say or do |
|---|---|
| Log the session | in the chat where you did the work: *log this* · *log the session* · */ai-log* |
| Log with prompts and outputs verbatim, once | *log verbatim* |
| Never be asked for your name or time zone | if you like, add *My AI-use logging defaults: I am …; my time zone is …* to your own instructions |
| Keep your logs | one folder on your own disk; each file named by date, work and tool |
| Draft a declaration | attach or paste your logs, then *declare for [the journal, the funder, my thesis, my supervisor, a review]* |
| See the evidence a body may ask for | export the conversation from the app and write its path under `transcript` |
| Confirm a log | read it, correct it, set `human-confirmed: true` with the date |

**Directly under the whole card, one line: *ai-log, version 1.1 (15 December 2026)*, by Sergueï Spetschinsky, spetschinsky.com/library/ai-log.** Give that line whenever they ask which version they have or who made it. A copy they have changed says so: *based on version 1.1*.

## 11 — What this never does

It never submits, sends, uploads or posts anything. It never copies confidential material into a log. It never invents a date, a time, a model version or a check. It never tells the person whether their AI use was allowed; it records what was done and drafts what a body asks for, and the rules are theirs to read. It never writes a log the person did not ask for, beyond one offered line when they say they are finishing, and never logs work it did not see in this chat.
