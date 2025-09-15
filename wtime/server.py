from fastapi import FastAPI, UploadFile, File, Form
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
import shutil
import os
from typing import List, Optional
import uuid
import asyncio
from concurrent.futures import ProcessPoolExecutor
from multiprocessing import Manager

from wtime.core import process_timesheet_csv, CONFIG

app = FastAPI()

# --- CORS Middleware ---
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Allows all origins
    allow_credentials=True,
    allow_methods=["*"],  # Allows all methods
    allow_headers=["*"],  # Allows all headers
)

# --- Shared task store using multiprocessing.Manager ---
manager = Manager()
tasks = manager.dict()

# --- Process Pool Executor for background tasks ---
executor = ProcessPoolExecutor(max_workers=2)

# Define a temporary directory for uploads
TEMP_DIR = "/tmp/wtime_uploads"
os.makedirs(TEMP_DIR, exist_ok=True)

def run_processing(task_id: str, input_path: str, output_path: str, projects: list[str], skip_llm: bool, tasks_proxy):
    """Wrapper function to run the CSV processing and update task status."""
    try:
        task_data = tasks_proxy[task_id]
        task_data['status'] = 'processing'
        tasks_proxy[task_id] = task_data

        asyncio.run(process_timesheet_csv(
            input_path=input_path,
            output_path=output_path,
            projects=projects,
            skip_llm=skip_llm
        ))
        
        task_data = tasks_proxy[task_id]
        task_data['status'] = 'completed'
        tasks_proxy[task_id] = task_data

    except Exception as e:
        task_data = tasks_proxy[task_id]
        task_data['status'] = 'error'
        task_data['error'] = str(e)
        tasks_proxy[task_id] = task_data

@app.post("/process/")
async def process_csv_endpoint(projects: Optional[List[str]] = Form(None), file: UploadFile = File(...), skip_llm: bool = Form(False)):
    """
    API endpoint to start processing a timesheet CSV file.
    Returns a task ID to check the status.
    """
    task_id = str(uuid.uuid4())
    temp_input_path = os.path.join(TEMP_DIR, file.filename)
    with open(temp_input_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)

    output_dir = CONFIG.get("paths", {}).get("output_dir", "data/processed/")
    base_filename = os.path.basename(temp_input_path)
    output_filename = base_filename.replace(".csv", "-enriched.csv")
    output_csv_path = os.path.join(output_dir, output_filename)

    os.makedirs(output_dir, exist_ok=True)

    tasks[task_id] = {"status": "pending", "output_path": output_csv_path}

    # Use an empty list if projects is None
    project_list = projects or []

    executor.submit(run_processing, task_id, temp_input_path, output_csv_path, project_list, skip_llm, tasks)

    return JSONResponse(content={"task_id": task_id})

@app.get("/status/{task_id}")
async def get_status(task_id: str):
    """Endpoint to check the status of a processing task."""
    task = tasks.get(task_id)
    if not task:
        return JSONResponse(status_code=404, content={"message": "Task not found"})
    return JSONResponse(content=task)

@app.get("/download/{task_id}")
async def download_file(task_id: str):
    """Endpoint to download the processed file."""
    task = tasks.get(task_id)
    if not task or task.get('status') != 'completed':
        return JSONResponse(status_code=404, content={"message": "File not ready or task not found"})
    
    output_path = task.get("output_path")
    return FileResponse(
        path=output_path,
        media_type='text/csv',
        filename=os.path.basename(output_path)
    )

@app.get("/")
def read_root():
    """A simple root endpoint to check if the server is running."""
    return {"message": "wtime server is running. Use the /docs endpoint for API details."}

# To run the server, use the command:
# uvicorn wtime.server:app --reload
