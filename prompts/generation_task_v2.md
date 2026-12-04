# Generation task v2

V2 adds exactly one provider-neutral sentence after the opening instruction in
the frozen `generation_task.md` Track A template. It does not add examples,
specific drawing techniques, a target palette or access to the reference.

## Additional instruction

```text
Create a visually explanatory scientific diagram, using graphics to communicate the mechanisms and relationships rather than primarily summarizing them in text boxes.
```

Existing pilot outputs remain v1. Do not relabel them as v2 or mix prompt
versions in one run directory. V2 is the default for newly prepared runs, not
authorization to generate any new drawings now.
