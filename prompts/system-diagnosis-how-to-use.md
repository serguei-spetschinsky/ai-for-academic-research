**How to use the System Diagnosis Prompt**

1. Open a new chat in the project you want to check.
2. Paste the prompt.
3. Under MY PROBLEM, at the very end, write what went wrong, as you would write it to a colleague, with an example. Or write nothing, for a general check-up.
4. Read the report, then answer OK to the fixes you want.
5. When Claude has written the new versions, open a new chat and try a request of the kind it suggests.

**When to use it.** When something goes wrong: tell Claude the problem the way you would tell a person, with an example; a problem told well is already most of the diagnosis. For a check-up: after any change to your instructions or files, or whenever you want, leave MY PROBLEM empty. In any project: it works the same in each.

**What it does.** It looks at your setup, not your work: your account instructions, your project instructions, and the files that tell Claude how to work. It finds every cause, because a problem often comes from two or three lines in different files working together, and it names what else depends on them so the fix breaks nothing you use; if a fix would still change how something else works for you, it says so and lets you choose. It reports first, briefly: at most three fixes, each with what will change for you, and two options with a recommendation where there is a real choice. It changes nothing until you say OK. It rewrites whole files, never pieces: you add nothing by hand, each changed file comes back complete, built from the version in use, with the old one kept and every removed line listed. Every time, it ends with what you do yourself, step by step. No old version stays in your project.

**Your answer.** "OK" takes all the fixes with Claude's recommendations, "OK 1 and 3" only those, "OK, 2b" another option. If the problem was about reasoning, run the test once more at a higher effort level.

**Built and tested on Opus.**

**A model problem.** A problem told well says what Claude does, what you wanted instead, where it happens, and that it comes back after you point it out. For example: *"When I ask Claude for feedback on my argument, it lists what is missing instead of helping me develop the reasoning. In my reading notes it breaks the format I set, and when I point it out it agrees, then does it again."*
