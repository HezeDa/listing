from fastapi import APIRouter, Request, Form
from fastapi.templating import Jinja2Templates
from fastapi.responses import RedirectResponse, HTMLResponse
from database import db
from bson import ObjectId

router = APIRouter()
templates = Jinja2Templates(directory="templates")

# 1. ГЛАВНАЯ СТРАНИЦА: Аналитика
@router.get("/", response_class=HTMLResponse)
async def get_home(request: Request):
    async with db.pg_pool.acquire() as conn:
        stats_records = await conn.fetch("""
            SELECT 
                sale_status, 
                COUNT(*) as total_count, 
                ROUND(AVG(price)::numeric, 2) as avg_price,
                SUM(price) as total_value
            FROM view_full_catalog 
            GROUP BY sale_status
        """)
    return templates.TemplateResponse(
        request=request, name="index.html", context={"stats": stats_records}
    )

# 2. СТРАНИЦА КАТАЛОГА: Реляционная СУБД (PostgreSQL)
@router.get("/catalog", response_class=HTMLResponse)
async def get_catalog(request: Request):
    async with db.pg_pool.acquire() as conn:
        # Убран LIMIT 15, теперь запрашиваются абсолютно все записи из представления
        catalog_records = await conn.fetch("SELECT * FROM view_full_catalog ORDER BY project_name, building_number, unit_number")
    return templates.TemplateResponse(
        request=request, name="catalog.html", context={"catalog": catalog_records}
    )

@router.post("/update_prices")
async def update_prices(building_id: int = Form(...), percentage: float = Form(...)):
    async with db.pg_pool.acquire() as conn:
        await conn.execute("CALL update_building_prices($1, $2)", building_id, percentage)
    return RedirectResponse(url="/catalog", status_code=303)

# 3. СТРАНИЦА МЕНЕДЖМЕНТА СТРУКТУРЫ (PostgreSQL INSERT)
@router.get("/management", response_class=HTMLResponse)
async def get_management(request: Request):
    return templates.TemplateResponse(request=request, name="management.html")

@router.post("/add_phase")
async def add_phase(phase_name: str = Form(...)):
    async with db.pg_pool.acquire() as conn:
        await conn.execute("INSERT INTO phases (phase_name) VALUES ($1)", phase_name)
    return RedirectResponse(url="/management", status_code=303)

@router.post("/add_project")
async def add_project(project_name: str = Form(...), phase_id: int = Form(...)):
    async with db.pg_pool.acquire() as conn:
        await conn.execute("INSERT INTO projects (project_name, phase_id) VALUES ($1, $2)", project_name, phase_id)
    return RedirectResponse(url="/management", status_code=303)

@router.post("/add_building")
async def add_building(building_number: str = Form(...), project_id: int = Form(...)):
    async with db.pg_pool.acquire() as conn:
        await conn.execute("INSERT INTO buildings (building_number, project_id) VALUES ($1, $2)", building_number, project_id)
    return RedirectResponse(url="/management", status_code=303)

@router.post("/add_unit")
async def add_unit(
    unit_number: str = Form(...), 
    floor: int = Form(...), 
    price: float = Form(...), 
    building_id: int = Form(...), 
    sale_status: str = Form(...)
):
    async with db.pg_pool.acquire() as conn:
        await conn.execute(
            """INSERT INTO units (unit_number, floor, price, building_id, sale_status) 
               VALUES ($1, $2, $3, $4, $5)""", 
            unit_number, floor, price, building_id, sale_status
        )
    return RedirectResponse(url="/catalog", status_code=303) # Перенаправляем в каталог, чтобы увидеть результат

# 4. СТРАНИЦА ПОЛЬЗОВАТЕЛЕЙ (PostgreSQL READ)
@router.get("/users", response_class=HTMLResponse)
async def get_users(request: Request):
    async with db.pg_pool.acquire() as conn:
        user_records = await conn.fetch("SELECT user_id, username, email, role FROM users ORDER BY user_id")
    return templates.TemplateResponse(
        request=request, name="users.html", context={"users": user_records}
    )

# 5. СТРАНИЦА ЗАЯВОК: Документоориентированная СУБД (MongoDB)
@router.get("/requests", response_class=HTMLResponse)
async def get_requests(request: Request):
    collection = db.mongo_db.viewing_requests
    cursor = collection.find().sort("_id", -1)
    requests_raw = await cursor.to_list(length=20)
    
    mongo_requests = []
    for req in requests_raw:
        req['_id'] = str(req['_id'])
        mongo_requests.append(req)

    return templates.TemplateResponse(
        request=request, name="requests.html", context={"mongo_requests": mongo_requests}
    )

@router.post("/submit_request")
async def submit_request(client_name: str = Form(...), contact_info: str = Form(...), unit_number: str = Form(...)):
    collection = db.mongo_db.viewing_requests
    await collection.insert_one({
        "client_name": client_name,
        "contact_info": contact_info,
        "unit_number": unit_number,
        "status": "Новая"
    })
    return RedirectResponse(url="/requests", status_code=303)

@router.post("/update_request_status/{req_id}")
async def update_request_status(req_id: str, new_status: str = Form(...)):
    collection = db.mongo_db.viewing_requests
    await collection.update_one({"_id": ObjectId(req_id)}, {"$set": {"status": new_status}})
    return RedirectResponse(url="/requests", status_code=303)

@router.post("/delete_request/{req_id}")
async def delete_request(req_id: str):
    collection = db.mongo_db.viewing_requests
    await collection.delete_one({"_id": ObjectId(req_id)})
    return RedirectResponse(url="/requests", status_code=303)