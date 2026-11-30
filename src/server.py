import os
from fastapi import FastAPI, Query, HTTPException
from fastapi.responses import HTMLResponse, JSONResponse, FileResponse
from src.database import add_credits_for_ad, get_stats
from src.config import settings

server_app = FastAPI()

@server_app.get("/")
@server_app.get("/health")
async def health_check():
    return JSONResponse(content={"status": "ok", "service": "NexusLoadBot"})

@server_app.get("/api/stats")
async def public_stats():
    stats = get_stats()
    return JSONResponse(content={"status": "ok", "stats": stats})

@server_app.get("/webapp", response_class=HTMLResponse)
async def serve_webapp(user_id: int = Query(...)):
    webapp_path = os.path.join(os.path.dirname(__file__), "static", "webapp.html")
    if not os.path.exists(webapp_path):
        raise HTTPException(status_code=404, detail="WebApp file not found")
    
    with open(webapp_path, "r", encoding="utf-8") as f:
        html_content = f.read()
    
    # Inject Monetag ad link dynamically
    html_content = html_content.replace("https://otieufta.com/4/placeholder", settings.MONETAG_DIRECT_LINK)
    return HTMLResponse(content=html_content)

@server_app.post("/api/reward-callback")
async def reward_callback(user_id: int = Query(...)):
    new_credits = add_credits_for_ad(user_id)
    return JSONResponse(content={"success": True, "credits": new_credits})
