from fastapi import FastAPI, HTTPException, Request, status, Path
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from pydantic import BaseModel, Field
from typing import Optional, Any, List
from datetime import datetime, timezone
import re

app = FastAPI(title="Team Task Manager API")

# --- DỮ LIỆU LƯU TRỮ ---
tasks_db = [
    {"id": 1, "title": "Thiết kế DB Shop AI", "description": "Xây dựng các lưu trữ bảng", "assignee": "QuyDev", "priority": 1, "status": "todo", "created_at": "2026-07-01T09:50:00Z", "internal_notes": "Cần bảo mật"},
]

# --- SCHEMAS ---
class TaskCreateSchema(BaseModel):
    title: str = Field(..., min_length=3, max_length=150)
    description: str
    assignee: str = Field(..., min_length=2)
    priority: int = Field(..., ge=1, le=5)

class TaskPublicResponse(BaseModel):
    id: int
    title: str
    description: str
    assignee: str
    priority: int
    status: str
    created_at: str

class ResponseAPI(BaseModel):
    statusCode: int
    message: str
    data: Optional[Any] = None
    error: Optional[Any] = None
    timestamp: str
    path: str

# --- HELPER: TẠO RESPONSE CHUẨN ---
def create_unified_response(status_code: int, message: str, data: Any, error: Any, request: Request):
    return JSONResponse(
        status_code=status_code,
        content=ResponseAPI(
            statusCode=status_code,
            message=message,
            data=data,
            error=error,
            timestamp=datetime.now(timezone.utc).isoformat(),
            path=request.url.path
        ).model_dump()
    )

# --- EXCEPTION HANDLERS ---
@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    return create_unified_response(422, "Lỗi: Dữ liệu đầu vào sai định dạng hoặc thiếu trường bắt buộc!", None, "ERR-VAL-422: Gateway validation error: Input json parameters datatype hints mismatch or core required fields missing.", request)

@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    return create_unified_response(exc.status_code, exc.detail, None, exc.headers.get("error"), request)

# --- ENDPOINTS ---

@app.post("/tasks", tags=["Task"], status_code=201)
def create_task(req: Request, data: TaskCreateSchema):
    if any(t["title"] == data.title for t in tasks_db):
        raise HTTPException(status_code=400, detail="Lỗi: Tiêu đề công việc này đã tồn tại trong nhóm!", headers={"error": "ERR-TASK-01: Task conflict"})
    
    new_task = {
        "id": max([t["id"] for t in tasks_db], default=0) + 1,
        **data.model_dump(),
        "status": "todo",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "internal_notes": "N/A"
    }
    tasks_db.append(new_task)
    return create_unified_response(201, "Tạo mới công việc nhóm thành công!", TaskPublicResponse(**new_task).model_dump(), None, req)

@app.get("/tasks/search", tags=["Task"])
def search_tasks(req: Request, keyword: Optional[str] = None, status: Optional[str] = None):
    k = keyword.lower() if keyword else ""
    filtered = [t for t in tasks_db if (k in t["title"].lower() or k in t["assignee"].lower()) and (status is None or t["status"] == status)]
    public_tasks = [TaskPublicResponse(**t).model_dump() for t in filtered]
    return create_unified_response(200, "Tìm kiếm thành công!", {"total": len(public_tasks), "tasks": public_tasks}, None, req)

@app.get("/tasks/{task_id}", tags=["Task"])
def get_task(req: Request, task_id: int = Path(...)):
    task = next((t for t in tasks_db if t["id"] == task_id), None)
    if not task:
        raise HTTPException(status_code=404, detail="Lỗi: Không tìm thấy ID công việc yêu cầu trong hệ thống!", headers={"error": "ERR-TASK-04"})
    return create_unified_response(200, "Thành công!", TaskPublicResponse(**task).model_dump(), None, req)

@app.put("/tasks/{task_id}", tags=["Task"])
def update_task(req: Request, task_id: int, data: dict):
    task = next((t for t in tasks_db if t["id"] == task_id), None)
    if not task:
        raise HTTPException(status_code=404, detail="Lỗi: Không tìm thấy ID công việc yêu cầu trong hệ thống!", headers={"error": "ERR-TASK-04"})
    if "status" in data and data["status"] not in ["todo", "in_progress", "done"]:
        raise HTTPException(status_code=400, detail="Lỗi: Trạng thái công việc cập nhật không đúng quy định!", headers={"error": "ERR-TASK-03"})
    
    task.update({k: v for k, v in data.items() if k not in ["id", "created_at"]})
    return create_unified_response(200, "Cập nhật thành công!", TaskPublicResponse(**task).model_dump(), None, req)

@app.delete("/tasks/{task_id}", tags=["Task"], status_code=204)
def delete_task(task_id: int):
    task = next((t for t in tasks_db if t["id"] == task_id), None)
    if not task:
        raise HTTPException(status_code=404, detail="Lỗi: Không tìm thấy ID công việc yêu cầu trong hệ thống!", headers={"error": "ERR-TASK-04"})
    tasks_db.remove(task)
    return None