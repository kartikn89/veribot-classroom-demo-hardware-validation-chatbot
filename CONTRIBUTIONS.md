# Individual contributions (Group 50) - TEMPLATE TO BE COMPLETED BY EACH MEMBER

> Faculty compares this file, the Git history and the Stream video. **Do not fill a row with work you did not do or commits that do not exist.** Registration numbers, commit hashes and video timestamps below are placeholders on purpose.

## Proposed module ownership (D5) - each member owns real code they can run on camera
| Member | Registration No. | Proposed technical module | Files / functions (starting point) | Commits | Video timestamp | Challenge and resolution |
|---|---|---|---|---|---|---|
| Karthik | [Reg - member to fill] | Verification engine and transactions | `services/verification.py` (`evaluate_verification`, `verify_revision`), `repositories/db.py` (`unit_of_work`), `tests/test_verification_gate.py` | [hashes - after you commit] | [mm:ss-mm:ss] | [member to write, e.g. tie-break rule, defect-scope finding] |
| Leo Raj | [Reg - member to fill] | Data model, requirements data and importer | `repositories/schema.sql`, `sqlite_repos.py`, `importer.py`, `seed.py`, real SBC CSV data, `tests/test_data_layer.py`, `test_importer.py` | [hashes] | [mm:ss-mm:ss] | [member to write] |
| Rajendra Prasad | [Reg - member to fill] | Retrieval, evaluation and testing | `retrieval/*`, `evaluation/*`, `scripts/trace_report.py`, `tests/test_retrieval.py`, `docs/D4_Testing/*` | [hashes] | [mm:ss-mm:ss] | [member to write, e.g. running E-RETR-01] |
| Sugan Gowtham | [Reg - member to fill] | Conversation: Qwen adapter, validation, dialogue, orchestrator, UI | `llm/*`, `nlp/*`, `dialogue/*`, `orchestrator.py`, `tools/executor.py`, `responses.py`, `ui/app.py`, `tests/test_conversation.py` | [hashes] | [mm:ss-mm:ss] | [member to write] |

The assignment names the roles D1/D2/D3/D4 differently from this table; D5 requires a real technical module per member, which is why ownership is split by module. If your group splits differently, edit the table and keep it truthful.

## AI assistance disclosure
The baseline code and documents in this repository were generated with Claude (Anthropic) from the D2 documents; see `docs/ai_assistance_disclosure.md`. Each member must read, run and be able to explain their module. Commit messages must describe what was actually changed and by whom.
