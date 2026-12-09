# Project-agent tests

These tests check the machinery of an **A2MC project agent**: a repository that carries A2MC's capability and its own project folder, made with the `create-project-agent` skill. Neither A2MC itself nor a public A2MC clone is a project agent.

`pytest.ini` leaves this folder out of a default run in every repository, so a bare `python -m pytest` never collects it. Run it on purpose, inside a project agent, by naming it:

```bash
python -m pytest tests/project_agent_tests
```

| file | what it checks |
|---|---|
| `test_clone_setup_project_hooks.py` | the framework's clone check and `scripts/setup_clone.sh` accept a project folder's own tracked hooks directory as `core.hooksPath`. It sets and unsets `core.hooksPath` in a scratch clone, so give each pytest session its own scratch folder |
| `test_adopt_project_harness.py` | `tools/adopt_project_harness.py` adopts the project harness from `templates/project_harness/`, and each adopted piece works |

The tests of the project-agent *builder* (`scripts/wrap_for_project_agent.sh` and the scaffold it calls) are not here: that code runs in A2MC, so its tests stay in A2MC's default run.
