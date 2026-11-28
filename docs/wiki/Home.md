Welcome to the Trooper's Coordinator Skills wiki!

These two skills set up a two-agent workflow: **the coordinator plans and reviews, a worker agent does the grunt work, and
the repo remembers everything.** The [README](https://github.com/Trooper-code/Trooper-s-Coordinator-Skills#readme) covers installing; this wiki covers how to use them well.

## Pages
1. [[Inspiration]]: why this exists, and how neural-network memory shaped it
2. [[The Workflow]]: the roles and the loop, starting a new project, and adding it to an existing one
3. [[Writing Agent Prompts]]: what makes a prompt the agent can run without you
4. [[Reviewing Agent Work]]: how the coordinator checks the agent's branch before merging
5. [[Session Handoffs]]: keeping context small and starting fresh chats with nothing lost
6. [[Agent Rules and Reports]]: `AGENTS.md`, agent profiles, reports in the repo, stop conditions
7. [[Long-Haul Tools]]: release mode, research import, XERJ index mode, copyright guard, version-aware facts, decisions, index, check scripts
8. [[Memory Model]]: the technical side: memory tiers, the RNN/LSTM comparison, token math
9. [[Tips and FAQ]]

## Why this works
- **Cost:** the reasoning model spends its tokens on judgment (planning, reviewing), not on reading huge files
  or long traces.
- **Context:** every finding goes into committed docs, so a new chat can pick up from one small file.
- **Trust:** nothing is merged until the coordinator has re-run the tests and you've tested it on your own machine.
