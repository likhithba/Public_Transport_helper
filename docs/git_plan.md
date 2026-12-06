# Git and GitHub plan (Group 87)

The brief says evaluators compare **commits ↔ contribution matrix ↔ video**. So every member must commit
their own files from their own GitHub account. Never commit with someone else's name, and never back-date a commit.

## 0. Each member, once
```powershell
git config --global user.name  "Your Full Name"
git config --global user.email "your-github-email@example.com"
```

## 1. Likhith (coordinator): create the repository
1. On GitHub create **BITS_Group87_P38_Public_Transport_Journey_Helper**. Make it private if your course allows
   private repos, and add the three members and the faculty as collaborators. Otherwise make it public. Do not add a README on GitHub.
2. Locally (copy the project to a folder **outside OneDrive** first, e.g. `C:\dev\`, to avoid sync locks):
```powershell
cd C:\dev\Group_87_P38_Public_Transport_Helper
git init -b main
git add .gitignore requirements.txt .env.example README.md STREAM_LINK.txt docs/problem_statement.md docs/architecture.md docs/diagrams docs/git_plan.md openspec
git commit -m "Project scaffold: README, requirements, problem statement and architecture (P38)"
git remote add origin https://github.com/<likhith-account>/BITS_Group87_P38_Public_Transport_Journey_Helper.git
git push -u origin main
```

## 2. Members commit their modules (in this order, each after `git pull`)
Each member: clone the repo, copy **only their files** from the shared project zip, run their tests, make one
genuine improvement of their own (suggestions below), then commit.

| Order | Member | `git add` these paths | Suggested own improvement (gives you a real "challenge resolved") |
|---|---|---|---|
| 1 | Keshav | `data/` `src/__init__.py` `src/route_service.py` `src/schedule_service.py` `tests/conftest.py` `tests/test_routes.py` `tests/test_schedules.py` | Add 2 stops + 1 route to the generator and a test that the new route is found |
| 2 | Mythili | `database/` `src/memory_manager.py` `src/config.py` `tests/test_memory.py` | Add a "list my past journeys" helper (`get_journeys`) test for the order/limit, or a session-expiry cleanup function |
| 3 | Ramesh | `src/validators.py` `src/entity_extractor.py` `src/intent_classifier.py` `tests/test_validation.py` `scripts/run_evidence.py` | **Experimental artifact:** label ~40 varied utterances, measure intent accuracy, commit the script + results (`evidence/intent_eval.md`) |
| 4 | Likhith | `src/tool_registry.py` `src/dialogue_manager.py` `src/response_generator.py` `src/conversation_manager.py` `app.py` `cli.py` `tests/test_conversation.py` `tests/test_ui.py` `docs/technical_design.md` | Integration commit; then e.g. show per-turn latency in the UI |

Commit messages should say what changed, e.g. `Route service: direct + 1-transfer search with intermediate stops`.

```powershell
git pull
git add <your paths>
python -m pytest -q          # after integration all tests must pass
git commit -m "<message>"
git push
```

## 2b. Likhith: shared LLM contract (right after the imports)
```powershell
git pull
git add src/llm_types.py tests/test_llm_types.py
git commit -m "Add shared LLM contract (LLMClient, FakeLLM, NLUResult) for NVIDIA parser work"
git push
```
Then everyone runs `git pull` and works on their branch from `openspec/changes/<their change>/tasks.md`.

## 3. Reviews, evidence, report
* Each member adds `docs/reviews/<name>_review.md` (cross-module review, Appendix A) in **their own commit**.
* Ramesh: run `python scripts\run_evidence.py` and commit `evidence/` (transcripts, test_results.md, tool_calls_log.csv).
* Add the screenshots, report PDF, `CONTRIBUTIONS.md` with real commit IDs (`git log --oneline --author="Name"`).

## 4. Tag and verify
```powershell
git tag -a assignment-1 -m "Assignment 1 Phase I submission"
git push origin assignment-1
```
Verify: clone into a fresh folder, follow the README from scratch, run the tests, start the app.
