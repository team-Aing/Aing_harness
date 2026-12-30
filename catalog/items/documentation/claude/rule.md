---
paths:
  - "**/*.md"
  - "**/*.mdx"
  - "docs/**"
---
# Documentation

- Update the docs in the same change when you alter something a reader relies on: commands,
  setup, configuration keys, environment variables, public APIs, defaults, or visible behavior.
  Internal refactoring needs none.
- Before writing, search for the old name or value and fix every place that states it.
- Put text where the project already keeps that kind of information. Follow its docs layout and
  index, and do not add a new file when a section in an existing one will do.
- State each fact once and link to it elsewhere. Do not copy values that code or a manifest
  already defines if a pointer is enough.
- Check commands, paths and names against the repository. Say which commands you ran and which
  you only read.
- Document what exists. Mark planned behavior as planned.
- Do not hand-edit generated docs. Change the source and run the project's generator.
