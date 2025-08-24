import pytest
from fastapi.testclient import TestClient
from wtime.server import app
import os

# Create a client for testing
client = TestClient(app)

# Path to the sample CSV file
SAMPLE_CSV_PATH = os.path.join(os.path.dirname(__file__), "sample_timesheet.csv")

def test_read_root():
    """Test the root endpoint."""
    response = client.get("/")
    assert response.status_code == 200
    assert response.json() == {"message": "wtime server is running. Use the /docs endpoint for API details."}

def test_process_csv_endpoint(monkeypatch):
    """Test the /process endpoint with mocking."""
    
    # --- Mocking Setup ---
    class MockArgs:
        input_path = None
        output_path = None
        projects = None

    def mock_process_timesheet_csv(input_path, output_path, projects):
        """A mock version of the core processing function."""
        MockArgs.input_path = input_path
        MockArgs.output_path = output_path
        MockArgs.projects = projects
        
        # Create a more realistic dummy output file
        with open(output_path, "w") as f:
            f.write("Datum;Kommt 1;Geht 1;Pause;Code;Bemerkungen\n")
            f.write("01.08.25;09:00;17:00;01:00;;Mocked LLM Result\n")

    # Apply the mock
    monkeypatch.setattr("wtime.server.process_timesheet_csv", mock_process_timesheet_csv)

    # --- Test Execution ---
    test_projects = ["project1", "project2"]
    with open(SAMPLE_CSV_PATH, "rb") as f:
        response = client.post(
            "/process/",
            files={"file": ("sample_timesheet.csv", f, "text/csv")},
            data={"projects": test_projects}
        )

    # --- Assertions ---
    assert response.status_code == 200
    assert "text/csv" in response.headers["content-type"]
    expected_output = "Datum;Kommt 1;Geht 1;Pause;Code;Bemerkungen\n01.08.25;09:00;17:00;01:00;;Mocked LLM Result\n"
    assert response.text == expected_output

    # Check if the mocked function was called with the right parameters
    assert MockArgs.input_path is not None
    assert "sample_timesheet.csv" in MockArgs.input_path
    assert MockArgs.output_path is not None
    assert "sample_timesheet-enriched.csv" in MockArgs.output_path
    assert MockArgs.projects == test_projects
