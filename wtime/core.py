from aw_client import ActivityWatchClient
from datetime import datetime, time, date, timezone
from collections import defaultdict
import pprint
from openai import OpenAI
import csv
import os
import tomlkit
import glob

# --- Configuration Loading ---
def load_config():
    """Loads the config.toml file from the project root."""
    try:
        with open("config.toml", "rb") as f:
            return tomlkit.load(f)
    except FileNotFoundError:
        print("ERROR: config.toml not found. Please ensure it exists in the project root.")
        exit(1)
    except Exception as e:
        print(f"ERROR: Could not parse config.toml: {e}")
        exit(1)

CONFIG = load_config()

# --- Constants from Config ---
MIN_DURATION_SECONDS = CONFIG.get("settings", {}).get("min_duration_seconds", 60)

def get_daily_activities(target_date: date) -> list[dict]:
    """
    Fetches and processes activity events from ActivityWatch for a given date.
    """
    client = ActivityWatchClient("wtime-core")
    hostname = client.get_info().get("hostname", "unknown")

    start_time = datetime.combine(target_date, time.min, tzinfo=timezone.utc)
    end_time = datetime.combine(target_date, time.max, tzinfo=timezone.utc)

    bucket_mapping = CONFIG.get("activitywatch", {}).get("bucket_mapping", [])
    
    # Replace placeholder for hostname in bucket IDs
    for item in bucket_mapping:
        item['id'] = item['id'].format(hostname=hostname)

    aggregated_activities = defaultdict(lambda: {"duration_seconds": 0, "source": "unknown"})
    available_buckets = client.get_buckets()

    print(f"Fetching and processing activities for {target_date.isoformat()}...")

    for item in bucket_mapping:
        source_name = item['source']
        bucket_id = item['id']
        
        if bucket_id not in available_buckets:
            print(f"  - Bucket '{bucket_id}' for source '{source_name}' not found. Skipping.")
            continue

        try:
            events = client.get_events(bucket_id=bucket_id, start=start_time, end=end_time)
            if not events:
                continue

            for event in events:
                duration = event.duration.total_seconds()
                if duration < MIN_DURATION_SECONDS:
                    continue

                app = event.data.get("app", "").lower()
                title = event.data.get("title", "").strip()

                if source_name == "vscode":
                    if "code" not in app:
                        continue
                
                if not title:
                    continue
                
                aggregated_activities[title]["duration_seconds"] += duration
                aggregated_activities[title]["source"] = source_name

        except Exception as e:
            print(f"  - Could not fetch events from {bucket_id}: {e}")

    result_list = [{"title": title, **data} for title, data in aggregated_activities.items()]
    result_list.sort(key=lambda x: x["duration_seconds"], reverse=True)
    return result_list

def categorize_activities_with_llm(activities: list[dict], projects: list[str]) -> str:
    """
    Categorizes a list of activities into projects using a local LLM.
    """
    print("\n--- Sending data to LLM for categorization ---")
    
    llm_config = CONFIG.get("services", {})
    base_url = llm_config.get("llm_base_url", "http://localhost:1234/v1")
    api_key = llm_config.get("llm_api_key", "not-needed")
    model = llm_config.get("llm_model", "local-model")

    try:
        client = OpenAI(base_url=base_url, api_key=api_key)
        activities_str = pprint.pformat(activities)

        system_prompt = ("""
        You are an expert assistant for a software developer. Your task is to categorize a list of daily activities into a predefined list of projects.
        The user will provide a list of projects and a list of activities. Each activity has a title, a duration in seconds, and a source (tmux, vscode, browser).
        Analyze the activities and assign them to the most relevant projects from the list.
        Your goal is to return a comma-separated list of the top 3 projects worked on during the day, ordered by total time spent.
        tmux and vscode activities are the most important indicators of development work.
        """
        )

        user_prompt = f"""
        Here are the projects:
        {projects}

        Here is the list of activities for the day:
        {activities_str}

        Based on this data, what are the top 3 projects for the day? Please provide the answer as a simple comma-separated string (e.g., "Project A, Project B, Internal").
        """

        completion = client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            temperature=0.2,
        )
        return completion.choices[0].message.content.strip()
    except Exception as e:
        print(f"  -> ERROR: Could not connect to LLM server at {base_url}")
        print(f"  -> Make sure LM Studio is running and the correct model '{model}' is loaded.")
        return f"Error: LLM connection failed - {e}"

def process_timesheet_csv(input_path: str, output_path: str, projects: list[str]):
    """
    Reads a timesheet CSV, enriches it with categorized activities, and writes a new CSV.
    """
    print(f"Starting CSV processing...\nInput: {input_path}\nOutput: {output_path}")
    
    output_dir = os.path.dirname(output_path)
    if not os.path.exists(output_dir):
        os.makedirs(output_dir)

    with open(input_path, mode='r', encoding='utf-8') as infile, \
         open(output_path, mode='w', encoding='utf-8', newline='') as outfile:
        
        reader = csv.DictReader(infile, delimiter=';')
        fieldnames = ["Datum", "Kommt 1", "Geht 1", "Pause", "Code", "Bemerkungen"]
        writer = csv.DictWriter(outfile, fieldnames=fieldnames, delimiter=';')
        writer.writeheader()

        for row in reader:
            if not row.get("Datum") or not row["Datum"].strip():
                continue

            new_row = {
                "Datum": row["Datum"],
                "Kommt 1": row["Startzeit"],
                "Geht 1": row["Endzeit"],
                "Pause": row["Pause"],
                "Code": "",
                "Bemerkungen": ""
            }

            absence = row.get("Abwesenheitstyp", "").lower()
            if "urlaub" in absence:
                new_row["Code"] = "U"
            elif "krank" in absence:
                new_row["Code"] = "K"
            elif new_row["Kommt 1"] and new_row["Geht 1"]:
                try:
                    target_date = datetime.strptime(row["Datum"], "%d.%m.%y").date()
                    print(f"\nProcessing date: {target_date}")
                    activities = get_daily_activities(target_date)
                    if activities:
                        llm_result = categorize_activities_with_llm(activities, projects)
                        new_row["Bemerkungen"] = llm_result
                    else:
                        print("- No relevant activities found.")
                except (ValueError, TypeError) as e:
                    print(f"- Could not process date {row['Datum']}: {e}")
            
            writer.writerow(new_row)
    print("\nCSV processing finished successfully!")

if __name__ == "__main__":
    
    # --- Configuration for Test Run ---
    
    # Dynamic input path using glob to find the latest file
    input_path_pattern = CONFIG.get("paths", {}).get("input_path", "data/raw/StempelUhr-*.csv")
    list_of_files = glob.glob(input_path_pattern)
    if not list_of_files:
        print(f"ERROR: No input file found matching pattern: {input_path_pattern}")
        exit(1)
    input_csv_path = max(list_of_files, key=os.path.getctime)
    print(f"Found latest input file: {input_csv_path}")

    # Output path
    output_dir = CONFIG.get("paths", {}).get("output_dir", "data/processed/")
    base_filename = os.path.basename(input_csv_path)
    output_filename = base_filename.replace(".csv", "-enriched.csv")
    output_csv_path = os.path.join(output_dir, output_filename)

    # Projects for categorization
    test_projects = CONFIG.get("settings", {}).get("projects", [])
    if not test_projects:
        print("ERROR: No projects defined in config.toml under [settings.projects]")
        exit(1)

    # Run the main processing function
    process_timesheet_csv(input_csv_path, output_csv_path, test_projects)
