# AI for Academic Research

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25072675.svg)](https://doi.org/10.5281/zenodo.25072675)

Tools I have built for researchers who work with AI: three skills and four prompts for Claude, a guide for any AI tool and three handouts. They are free, and you may share and adapt them under the licences below.

Each one also has its page in the Library of my website, [spetschinsky.com](https://spetschinsky.com/library/).

## Skills

A skill is a folder of instructions that Claude reads when your request calls for it. These three were built and tested in Claude; they follow the open Agent Skills format, which other assistants also read.

- **[academic-writing](skills/academic-writing/)** corrects and revises academic text: chapters, articles, abstracts, grant text, cover letters, replies to reviewers. When you ask it to improve, tighten or rewrite, it first shows what it would change, and you choose. *Version 2.6, 15 December 2026.*
- **[ai-log](skills/ai-log/)** drafts a log of how you used AI in a working session. From your logs, it drafts the declaration of AI use that a journal, a funder or your university asks for. *Version 1.1, 15 December 2026.*
- **[hallucination-check](skills/hallucination-check/)** looks each reference up in the scholarly databases and marks those it could not find or could not check. It is far from reliable: I would use it only to see which references to check by hand first, never to decide whether a reference is real. *Version 1.7, 15 December 2026.*

## Prompts

Each prompt is a text you paste into Claude. Use the model named beside it, the one it was built and tested on.

- **[System Prompt Creation Prompt](prompts/system-prompt-creation-prompt.txt)** has Claude set itself up as your assistant for reading, thinking, writing and revising: from what you send it about yourself, it writes the standing instructions for your account. Paste it into a new chat. *Version 7.6 · built and tested on Opus, effort medium.*
- **[Reviewer Project Instructions Creation Prompt](prompts/reviewer-project-instructions-creation-prompt.txt)** builds a reviewer, a project whose instructions make Claude read your drafts the way one particular reader would, so that you hear that reader's critique before they see anything. *Version 2.2 · built and tested on Opus, effort medium.*
- **[System Diagnosis Prompt](prompts/system-diagnosis-prompt.txt)** looks at your account instructions, your project instructions and the files that tell Claude how to work, finds what most gets in the way, and fixes it once you say OK. [How to use it](prompts/system-diagnosis-how-to-use.md). *Version 1.1 · built and tested on Opus.*
- **Project Builder** sets up your other projects: describe some work in a sentence, and it writes the new project's name, its instructions, what to do with your documents and how to start. Create a project, paste [the instructions](prompts/project-builder-instructions.txt) into its instructions and add [the context file](prompts/project-builder-context-file.txt) to its files. *Version 3.4 · built and tested on Opus, effort medium.*

## For any AI tool

- **[AI Disclosure Statement Guide](prompts/ai-disclosure-statement-guide.txt)** is a file for your AI tool. It asks you a few questions about how you used AI, then drafts the disclosure statement for your thesis, paper or grant proposal. Open a new chat in ChatGPT, Claude, Gemini or the tool you use, and attach the file or paste its text. Before you submit, check the current page of your journal, your funder or your university, because the rules change. [Read more](https://spetschinsky.com/library/ai-disclosure-statement-guide/). *Version 1.0, 16 December 2026.*

## Handouts

- **[Connectors for Claude](handouts/connectors-for-claude.pdf)**. A menu of the connectors worth a researcher's look: your own Google or Microsoft 365 first, the free ones, seven habits, official data sources, what is worth paying for, and more by what you do. [Read it online](https://spetschinsky.com/library/connectors-for-claude/). *Version of 14 December 2026.*
- **[Ten Tips for Writing with AI](handouts/ten-tips-for-writing-with-ai.pdf)**. A cheat sheet for researchers who write with an AI assistant: ten habits, the most important first. [Read it online](https://spetschinsky.com/library/ten-tips-for-writing-with-ai/). *Version of 22 September 2026.*
- **[AI, Research Integrity and Data Safety](handouts/ai-research-integrity-and-data-safety.pdf)**. The research-integrity guidelines that govern AI use, the conditions under which research data about people can go into AI, and how I approach them. [Read it online](https://spetschinsky.com/library/ai-research-integrity/). *Version of October 2026.*

## Installing a skill

**In the Claude app** (web, desktop or mobile), download the skill's ZIP from [downloads/](downloads/) and upload it where the app lists your skills; Anthropic's article [Using skills in Claude](https://support.claude.com/en/articles/12512180-using-skills-in-claude) shows where that is in your version. An uploaded skill does not update itself. For a new version, download the ZIP again and upload it in place of the old one.

**In Claude Code**, add this repository as a plugin catalogue once, then install the skills you want:

```
/plugin marketplace add serguei-spetschinsky/ai-for-academic-research
/plugin install academic-writing@ai-for-academic-research
/plugin install ai-log@ai-for-academic-research
/plugin install hallucination-check@ai-for-academic-research
```

Claude Code leaves automatic updates off for catalogues outside Anthropic's own, so new versions do not reach you by themselves. Switch them on under `/plugin`, in the Marketplaces tab, or run `/plugin marketplace update ai-for-academic-research` when you want the newest versions.

## Versions

The earlier versions of the skills are kept in [downloads/versions/](downloads/versions/): academic-writing [version 2.5 of 10 December 2026](downloads/versions/academic-writing-2.5.zip), [academic version 2.4 of 28 November 2026](downloads/versions/academic-2.4.zip); ai-log [version 1.0 of 10 December 2026](downloads/versions/ai-log-1.0.zip), [the build of 3 November 2026](downloads/versions/ai-log-3-november-2026.zip); hallucination-check [version 1.6 of 10 December 2026](downloads/versions/hallucination-check-1.6.zip), [version 1.5 of 14 October 2026](downloads/versions/hallucination-check-1.5.zip). The [Downloads page](https://spetschinsky.com/library/downloads/) of my website lists the same versions.

## Licence

The texts, meaning the skills' instructions, the prompts, the guide and the handouts, are under [Creative Commons Attribution 4.0](LICENSE): you may share and adapt them, commercially too, as long as you credit me and link the licence. The skills' scripts are under the [MIT licence](LICENSE-CODE). The reference checker in hallucination-check adapts [ref-verify](https://github.com/Moonweave-Research/ref-verify), published under the MIT licence; its notice is kept at the head of the script.

## How to cite

GitHub's "Cite this repository" button, in the right-hand column, gives the reference in APA and BibTeX from [CITATION.cff](CITATION.cff). In short:

Spetschinsky, S. (2026). *AI for Academic Research* (version 2026.12.16). Zenodo. https://doi.org/10.5281/zenodo.25072675

This DOI always leads to the newest version. Each release also has its own DOI, listed on [Zenodo](https://doi.org/10.5281/zenodo.25072675).

## About

I am Sergueï Spetschinsky, and I teach researchers to work with AI, in courses and in one-to-one coaching. The rest of my Library is on [spetschinsky.com](https://spetschinsky.com).
