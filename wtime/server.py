from fastapi import FastAPI, UploadFile, File, Form
from fastapi.responses import FileResponse
import shutil
import os
from typing import List

from wtime.core import process_timesheet_csv, CONFIG

app = FastAPI()

# Define a temporary directory for uploads
TEMP_DIR = "/tmp/wtime_uploads"
os.makedirs(TEMP_DIR, exist_ok=True)

@app.post("/process/")
async def process_csv_endpoint(projects: List[str] = Form(...), file: UploadFile = File(...)):
    """
    API endpoint to process a timesheet CSV file.

    - **projects**: A list of project names.
    - **file**: The CSV file to process.
    """
    temp_input_path = os.path.join(TEMP_DIR, file.filename)
    with open(temp_input_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)

    output_dir = CONFIG.get("paths", {}).get("output_dir", "data/processed/")
    base_filename = os.path.basename(temp_input_path)
    output_filename = base_filename.replace(".csv", "-enriched.csv")
    output_csv_path = os.path.join(output_dir, output_filename)

    # Ensure the output directory from config exists
    os.makedirs(output_dir, exist_ok=True)

    process_timesheet_csv(
        input_path=temp_input_path,
        output_path=output_csv_path,
        projects=projects
    )

    return FileResponse(
        path=output_csv_path, 
        media_type='text/csv',
        filename=os.path.basename(output_csv_path)
    )

@app.get("/")
def read_root():
    """A simple root endpoint to check if the server is running."""
    return {"message": "wtime server is running. Use the /docs endpoint for API details."}

# To run the server, use the command:
# uvicorn wtime.server:app --reload
