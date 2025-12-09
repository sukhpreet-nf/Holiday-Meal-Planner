# AI Usage Log (Apart from OpenAI)

Document where AI assisted in building this project. 

- **[2025-12-08] Prompt design** — Used ChatGPT to craft the prompt enforcing cuisines_to_avoid and include_dishes/include_cuisines; added ingredients to menu output.
- **[2025-12-08] Code generation** — Used Copilot to scaffold FastAPI `PlanRequest`/`PlanResponse` models and `/api/plan` route.
- **[2025-12-08] Refactor** — Asked Copilot to add PrettyJSONResponse for indented JSON responses.
- **[2025-12-09] Frontend** — Used ChatGPT to draft `streamlit_app.py` form and rendering blocks.
- **[2025-12-09] Debugging** — Prompted ChatGPT to fix OpenAI SDK call (switched to `chat.completions.create`) after a 500 error.
- **[2025-12-09] Prompt iteration** — Tightened rules to enforce must-include dishes/cuisines and exclude blocked cuisines; added timebox guidance.
