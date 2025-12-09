import os
import json
from datetime import datetime
from typing import List, Optional, Literal

import httpx
from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from dotenv import load_dotenv
from openai import AsyncOpenAI

load_dotenv()

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
SPOONACULAR_KEY = os.getenv("SPOONACULAR_KEY")

if not OPENAI_API_KEY:
    raise RuntimeError("Missing OPENAI_API_KEY")

client = AsyncOpenAI(api_key=OPENAI_API_KEY)

class PrettyJSONResponse(JSONResponse):
    def render(self, content) -> bytes:
        return json.dumps(content, ensure_ascii=False, allow_nan=False, indent=2).encode("utf-8")

app = FastAPI(
    title="Holiday Hosting Helper",
    version="0.1.1",
    default_response_class=PrettyJSONResponse,
)

# ---------- Models ----------
Tone = Literal["holiday", "formal", "casual", "summer-bbq", "brand"]

class PlanRequest(BaseModel):
    headcount: int = Field(..., ge=1, le=50)
    dietary: List[str] = Field(default_factory=list)
    cuisines_to_avoid: List[str] = Field(default_factory=list)
    include_dishes: List[str] = Field(default_factory=list)      # new
    include_cuisines: List[str] = Field(default_factory=list)    # new
    budget: Literal["low", "medium", "high"] = "medium"
    timebox_minutes: Optional[int] = Field(None, ge=30, le=600)
    event_time_iso: Optional[str] = None
    location: Optional[str] = None
    tone: Tone = "holiday"
    notes: Optional[str] = None

class Recipe(BaseModel):
    title: str
    course: Optional[str] = None
    ingredients: List[str] = Field(default_factory=list)
    cookTimeMins: Optional[int] = None
    dietTags: List[str] = Field(default_factory=list)
    cuisines: List[str] = Field(default_factory=list)

class PlanResponse(BaseModel):
    menu: List[dict]       # each item will include ingredients
    shopping: List[dict]
    timeline: List[dict]
    setup: List[str]
    notes: str

# ---------- Helpers ----------
ALLOWED_DIETS = {
    "vegetarian", "vegan", "gluten free", "ketogenic", "paleo",
    "primal", "whole 30", "pescetarian", "lacto-vegetarian", "ovo-vegetarian"
}

def sanitize_dietary(diets: List[str]) -> List[str]:
    cleaned = []
    for d in diets:
        lower = d.strip().lower()
        if lower in ALLOWED_DIETS:
            cleaned.append(lower)
        # anything else (e.g., "non-vegetarian") is ignored => no filter
    return cleaned

def normalize_list(list_in: List[str]) -> List[str]:
    return [c.strip().lower() for c in list_in if c.strip()]

# ---------- External fetch ----------
async def fetch_recipes(dietary: List[str], cuisines_to_avoid: List[str], include_cuisines: List[str]) -> List[Recipe]:
    avoid = set(normalize_list(cuisines_to_avoid))
    include_c = normalize_list(include_cuisines)
    diet_filters = sanitize_dietary(dietary)

    # Stub fallback if no API key
    if not SPOONACULAR_KEY:
        stub = [
            Recipe(
                title="Roasted Veg Platter with Herb Dip",
                course="starter",
                ingredients=["carrots", "parsnips", "olive oil", "herbs", "yogurt"],
                cookTimeMins=35,
                dietTags=["vegetarian", "gluten free"],
                cuisines=["american"],
            ),
            Recipe(
                title="Cranberry Orange Glazed Chicken",
                course="main",
                ingredients=["chicken thighs", "cranberries", "orange", "garlic"],
                cookTimeMins=45,
                dietTags=["gluten free"],
                cuisines=["american"],
            ),
            Recipe(
                title="Pear and Walnut Salad",
                course="side",
                ingredients=["pears", "walnuts", "greens", "vinaigrette"],
                cookTimeMins=15,
                dietTags=["vegetarian"],
                cuisines=["french"],
            ),
            Recipe(
                title="Spiced Hot Chocolate",
                course="drink",
                ingredients=["cocoa", "milk", "cinnamon", "nutmeg"],
                cookTimeMins=10,
                dietTags=["vegetarian"],
                cuisines=["american"],
            ),
        ]
        filtered_stub = [
            r for r in stub
            if not (set(c.lower() for c in r.cuisines) & avoid)
        ]
        if include_c:
            filtered_stub = [
                r for r in filtered_stub
                if set(r.cuisines) & set(include_c)
            ] or filtered_stub  # fallback to original filtered_stub if empty
        return filtered_stub

    params = {
        "apiKey": SPOONACULAR_KEY,
        "number": 40,  # fetch more to allow filtering
        "addRecipeInformation": True,
        "instructionsRequired": True,
    }
    if diet_filters:
        params["diet"] = ",".join(diet_filters)
    if include_c:
        # Spoonacular cuisine param is inclusive; we still filter ourselves below
        params["cuisine"] = ",".join(include_c)

    url = "https://api.spoonacular.com/recipes/complexSearch"
    async with httpx.AsyncClient(timeout=15) as http:
        resp = await http.get(url, params=params)
        if resp.status_code != 200:
            raise HTTPException(status_code=502, detail="Recipe API error")
        data = resp.json().get("results", [])

    recipes: List[Recipe] = []
    for r in data:
        cuisines = [c.lower() for c in r.get("cuisines", [])]
        if set(cuisines) & avoid:
            continue
        recipes.append(
            Recipe(
                title=r.get("title", "Recipe"),
                course=None,
                ingredients=[i.get("original", "") for i in r.get("extendedIngredients", [])],
                cookTimeMins=r.get("readyInMinutes"),
                dietTags=r.get("diets", []),
                cuisines=cuisines,
            )
        )
    if include_c:
        preferred = [r for r in recipes if set(r.cuisines) & set(include_c)]
        if preferred:
            recipes = preferred
    return recipes[:20]

# ---------- AI prompt ----------
PLAN_PROMPT = """You are an event-hosting planner. Given candidate recipes and constraints, produce a coherent plan.
Return JSON only in this exact shape:
{
  "menu": [{ "course": "starter|main|side|dessert|drink", "title": "", "diet": [], "ingredients": [], "why": "" }],
  "shopping": [{ "item": "", "qty": "", "when": "day-before|day-of" }],
  "timeline": [{ "time": "T-24h|T-6h|T-2h|T-0h", "task": "" }],
  "setup": ["tip1", "tip2"],
  "notes": "brief rationale"
}
Rules:
- Hard requirements: include all dish names in include_dishes; include at least one dish from each include_cuisines.
- Do not use any recipe whose cuisines intersect cuisines_to_avoid.
- Honor dietary constraints strictly.
- Keep total active cook time under the timebox if provided.
- Scale quantities to headcount.
- Seasonal tone applies to wording only; structure stays the same.
- Be concise and practical.
- Include ingredients for each menu item (list of strings).
"""

# ---------- AI orchestration ----------
async def generate_plan(req: PlanRequest, recipes: List[Recipe]) -> PlanResponse:
    event_time = None
    if req.event_time_iso:
        try:
            event_time = datetime.fromisoformat(req.event_time_iso)
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid event_time_iso")

    messages = [
        {"role": "system", "content": PLAN_PROMPT},
        {"role": "user", "content": f"""
headcount: {req.headcount}
dietary: {req.dietary}
cuisines_to_avoid: {req.cuisines_to_avoid}
include_dishes: {req.include_dishes}
include_cuisines: {req.include_cuisines}
budget: {req.budget}
timebox_minutes: {req.timebox_minutes}
event_time: {event_time.isoformat() if event_time else "unspecified"}
tone: {req.tone}
notes: {req.notes}
candidateRecipes: { [r.model_dump() for r in recipes] }
"""},
    ]

    resp = await client.chat.completions.create(
        model="gpt-4o-mini",
        messages=messages,
        temperature=0.4,
        response_format={"type": "json_object"},
    )
    raw = resp.choices[0].message.content
    try:
        content = json.loads(raw)
        return PlanResponse(**content)
    except Exception:
        raise HTTPException(status_code=502, detail="AI returned invalid format")

# ---------- Routes ----------
@app.post("/api/plan", response_model=PlanResponse)
async def plan(req: PlanRequest):
    recipes = await fetch_recipes(req.dietary, req.cuisines_to_avoid, req.include_cuisines)
    if not recipes:
        raise HTTPException(statuscode=502, detail="No recipes found after applying cuisine filters")
    plan = await generate_plan(req, recipes)
    return plan

@app.get("/health")
async def health():
    return {"ok": True}