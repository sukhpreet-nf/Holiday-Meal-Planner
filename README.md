# Holiday Hosting Helper (FastAPI + Streamlit)

Generate a holiday-ready hosting plan in one click: menu (with ingredients), shopping list, cooking timeline, and setup tips. Supports must-include dishes and cuisines, exclusions, dietary filters, tone presets, and a per-headcount shopping list.

## What it does
- **AI planning on external data**: pulls recipes from Spoonacular (or a stub fallback) and uses OpenAI (`gpt-4o-mini`) to assemble a coherent menu, shopping list, and timeline.
- **Inputs**: headcount, dietary filters, cuisines_to_avoid, include_dishes, include_cuisines, budget, timebox_minutes, event time, tone, notes.
- **Outputs**: menu items with ingredients, shopping list (with when-to-buy), timeline, setup tips, notes.
- **Seasonal tone**: toggle `tone` (holiday | formal | casual | summer-bbq | brand).

## Quick Video Walkthrough

- https://drive.google.com/file/d/1y9NLrRL3oZmJY7x3gA78iKzicU-57wDM/view?usp=sharing

## Quickstart
1) **Env & deps**
   ```bash
   python -m venv .venv && source .venv/bin/activate
   pip install -r requirements.txt
   ```
2) **Environment**
   - Copy `.env.example` → `.env`
   - Set `OPENAI_API_KEY`
   - Optionally set `SPOONACULAR_KEY` (leave blank for stub recipes)
   - `API_BASE_URL` defaults to `http://localhost:8000`
3) **Run API**
   ```bash
   uvicorn app.main:app --reload --port 8000
   ```
4) **Test API**
   ```bash
   curl -X POST http://localhost:8000/api/plan \
     -H "Content-Type: application/json" \
     -d '{
       "headcount": 8,
       "dietary": ["non-vegetarian"],
       "cuisines_to_avoid": ["indian"],
       "include_dishes": ["Butter Chicken"],
       "include_cuisines": ["thai"],
       "budget": "medium",
       "timebox_minutes": 120,
       "event_time_iso": "2025-12-09T18:00:00",
       "tone": "holiday"
     }' | jq
   ```
5) **Run UI (Streamlit)** — in another shell with venv active:
   ```bash
   streamlit run streamlit_app.py
   ```
   The UI POSTs to `API_BASE_URL` (from `.env`).

## API
- `POST /api/plan`
  - Body fields:
    - `headcount` (int, 1–50)
    - `dietary` (list of recognized diets; anything else = no filter)
    - `cuisines_to_avoid` (list)
    - `include_dishes` (list, must-include by name)
    - `include_cuisines` (list, must be represented)
    - `budget` (low | medium | high)
    - `timebox_minutes` (int, optional; max active cooking time target)
    - `event_time_iso` (ISO datetime string, optional)
    - `tone` (holiday | formal | casual | summer-bbq | brand)
    - `notes`, `location` (optional)
  - Response: `{ menu[], shopping[], timeline[], setup[], notes }`
    - `menu[]` includes `ingredients` per item.
- `GET /health`

## Behaviors & constraints
- **Dietary**: recognized filters → vegetarian, vegan, gluten free, ketogenic, paleo, primal, whole 30, pescetarian, lacto-vegetarian, ovo-vegetarian. “non-vegetarian” means “no diet filter.”
- **Cuisine exclusions**: `cuisines_to_avoid` are filtered server-side before AI; also reinforced in the prompt.
- **Must-haves**: `include_dishes` must appear; `include_cuisines` must be represented (AI will synthesize if not found in fetched recipes).
- **Timebox**: `timebox_minutes` is a target to keep active cooking under that duration.
- **Budget**: qualitative guidance; no live pricing.
- **Fallback**: if `SPOONACULAR_KEY` is empty, a stub catalog is used.

## Known limitations
- External API availability/rate limits (Spoonacular).
- Synthesized must-include dishes/cuisines if not in fetched results.
- Budget is approximate; no price API.
