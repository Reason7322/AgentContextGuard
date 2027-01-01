# AgentContextGuard

Shared Forge/Qwen/Glimmer/KatCoder/ChatGPT engineering project.

## Workspace ownership

- Forge: /home/reason/Projects/ForgeProjects/AgentContextGuard
- Qwen: /home/reason/Projects/QwenProjects/AgentContextGuard
- Glimmer: /home/reason/Projects/GlimmerProjects/AgentContextGuard
- KatCoder: /home/reason/Projects/KatCoderProjects/AgentContextGuard
- ChatGPT: /home/reason/Projects/ChatGPTProjects/AgentContextGuard
- Neutral exchange: /home/reason/Projects/AgentHandoff/AgentContextGuard.git
- Durable GitHub mirror: https://github.com/Reason7322/AgentContextGuard

Use the handoff remote for agent-to-agent transfer.
Use the github remote for durable off-machine checkpoints.
Every meaningful checkpoint must push and verify the same branch/SHA on both remotes.
Do not merge into main merely to checkpoint.
Do not copy working directories between agents.
Use /home/reason/Projects/ChatGPTProjects/GitSafety/gitsafety clone URL DIR for further clones. Plain Git clones lack local hooks.
Before publication run /home/reason/Projects/ChatGPTProjects/GitSafety/gitsafety release [archives...].
